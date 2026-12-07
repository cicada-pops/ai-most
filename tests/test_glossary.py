"""Glossary hygiene (CLAUDE.md, Terminology): every link into docs/glossary.md lands on a real entry, every entry's
owning-definition target exists, and every entry is actually linked from somewhere (orphan terms drift).

The archive is exempt: archived changes freeze wording and paths at close-out time.

A change's prose files (proposal, design, each spec delta; not tasks.md) must link a glossary term at its first use."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
GLOSSARY = os.path.join(ROOT, "docs", "glossary.md")


def _markdown_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in (".git", "node_modules", "archive", ".work", "__pycache__")]
        for fn in filenames:
            if fn.endswith(".md"):
                yield os.path.join(dirpath, fn)


def _heading_anchors(text):
    """GitHub-style anchors from ### headings: lowercase, spaces to dashes."""
    return {re.sub(r"\s+", "-", h.strip().lower()) for h in re.findall(r"^### (.+)$", text, re.M)}


# Glossary terms that are also everyday English: a plain-English use of them is not a use of the term, so the
# first-use check skips them (the link requirement still applies to the multi-word terms and the rest).
EXEMPT_FIRST_USE = {
    "person",   # ordinary noun for a human
    "trigger",  # verb as often as the domain term
    "fill",     # verb
    "origin",   # git remote and plain English
    "journal",  # generic log noun
    "wake",     # verb
    "resume",   # verb
    "nudge",    # verb
    "streak",   # plain English
    "courier",  # plain English
}


def _glossary_terms(text):
    return re.findall(r"^### (.+)$", text, re.M)


def _anchor(term):
    return re.sub(r"\s+", "-", term.strip().lower())


def _prose_only(text):
    """Blank (keeping line numbers) everything that is not prose: fences, headings, `Test:` lines, code spans, links."""
    out, fenced = [], False
    for line in text.split("\n"):
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
            out.append("")
        elif fenced or line.startswith("#") or re.match(r"\s*(?:[-*]\s+)?\**Test:", line):
            out.append("")
        else:
            line = re.sub(r"`[^`]*`", " ", line)
            line = re.sub(r"\[[^\]]*\]\([^)]*\)", " ", line)
            out.append(line)
    return out


def first_use_misses(text, terms, exempt=EXEMPT_FIRST_USE):
    """[(term, line)] for terms used in prose with no link to docs/glossary.md#<anchor> anywhere in the file."""
    lines = _prose_only(text)
    misses = []
    for term in sorted(terms, key=len, reverse=True):  # longer terms claim their words first
        pat = re.compile(r"\b%s(?:s|es)?\b" % re.escape(term).replace(r"\ ", r"\s+"), re.I)
        first = None
        for i, line in enumerate(lines):
            if pat.search(line):
                if first is None:
                    first = i + 1
                lines[i] = pat.sub(lambda m: " " * len(m.group(0)), line)
        if first and term.lower() not in exempt and ("glossary.md#" + _anchor(term) + ")") not in text:
            misses.append((term, first))
    return sorted(misses, key=lambda m: m[1])


def _change_prose_files():
    base = os.path.join(ROOT, "openspec", "changes")
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d != "archive"]
        for fn in filenames:
            if fn.endswith(".md") and fn != "tasks.md":
                yield os.path.join(dirpath, fn)


class Glossary(unittest.TestCase):
    def setUp(self):
        with open(GLOSSARY, encoding="utf-8") as fh:
            self.glossary = fh.read()
        self.anchors = _heading_anchors(self.glossary)

    def test_incoming_links_resolve(self):
        for path in _markdown_files():
            if os.path.realpath(path) == os.path.realpath(GLOSSARY):
                continue
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            for m in re.finditer(r"\]\([^)]*docs/glossary\.md#([^)]+)\)", text):
                self.assertIn(m.group(1), self.anchors,
                              "%s links to docs/glossary.md#%s, which has no such entry"
                              % (os.path.relpath(path, ROOT), m.group(1)))

    def test_relative_links_resolve(self):
        """An anchor can be right and the path still wrong: a delta in openspec/changes/<name>/specs/<cap>/ is deeper
        than the canon it will be applied into, and the same number of `../` lands inside openspec/."""
        for path in _markdown_files():
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            for m in re.finditer(r"\]\(([^)\s]+)\)", text):
                target = m.group(1).split("#")[0]
                if not target or target.startswith(("http://", "https://", "mailto:")):
                    continue
                resolved = os.path.normpath(os.path.join(os.path.dirname(path), target))
                self.assertTrue(os.path.exists(resolved),
                                "%s links to %s, which resolves to missing %s"
                                % (os.path.relpath(path, ROOT), m.group(1), os.path.relpath(resolved, ROOT)))

    def test_entry_targets_exist(self):
        rel = re.findall(r"Defined in: \[`[^`]+`\]\(([^)]+)\)", self.glossary)
        self.assertGreater(len(rel), 0, "no 'Defined in' links parsed — the glossary format changed")
        for target in rel:
            target = target.split("#")[0]
            if not target.startswith("http"):
                self.assertTrue(os.path.exists(os.path.normpath(os.path.join(ROOT, "docs", target))),
                                "glossary points at missing %s" % target)

    def test_every_entry_is_linked(self):
        linked = set()
        for path in _markdown_files():
            if os.path.realpath(path) == os.path.realpath(GLOSSARY):
                continue
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            linked.update(re.findall(r"docs/glossary\.md#([^)]+)\)", text))
        for anchor in sorted(self.anchors):
            self.assertIn(anchor, linked,
                          "glossary entry '%s' is linked from no document — define it where it is used or drop it"
                          % anchor)

    def test_first_use_is_linked_in_open_changes(self):
        terms = _glossary_terms(self.glossary)
        problems = []
        for path in sorted(_change_prose_files()):
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            for term, line in first_use_misses(text, terms):
                problems.append("%s: term '%s' first used at line %d without a link to docs/glossary.md#%s"
                                % (os.path.relpath(path, ROOT), term, line, _anchor(term)))
        self.assertEqual(problems, [], "\n" + "\n".join(problems))


class FirstUse(unittest.TestCase):
    TERMS = ["edge", "edge account", "request card", "card", "owner"]
    LINK = "[edge](../docs/glossary.md#edge)"

    def misses(self, text):
        return first_use_misses(text, self.TERMS)

    def test_missing_link_fails_with_first_line(self):
        self.assertEqual(self.misses("intro\nthe edge sends it\nedge again\n"), [("edge", 2)])

    def test_link_present_passes(self):
        self.assertEqual(self.misses("the %s sends it\n" % self.LINK), [])

    def test_code_span_fence_heading_and_test_line_do_not_count(self):
        text = "# The edge\nuse `edge` here\n```\nedge\n```\nTest: edge works\n[edge](x.md)\n"
        self.assertEqual(self.misses(text), [])

    def test_longer_term_wins(self):
        text = "an edge account and a request card\n"
        self.assertEqual(self.misses(text), [("edge account", 1), ("request card", 1)])
        linked = "[edge account](../docs/glossary.md#edge-account) [request card](../docs/glossary.md#request-card)\n"
        self.assertEqual(self.misses(linked + "edge account\n"), [])

    def test_exempt_term_is_skipped(self):
        self.assertEqual(first_use_misses("a person\n", ["person"]), [])

    def test_tasks_and_archive_are_ignored(self):
        import tempfile
        global ROOT
        saved = ROOT
        with tempfile.TemporaryDirectory() as tmp:
            for rel in ("openspec/changes/c/tasks.md", "openspec/changes/archive/old/proposal.md",
                        "openspec/changes/c/proposal.md", "openspec/changes/c/specs/x/spec.md"):
                full = os.path.join(tmp, rel)
                os.makedirs(os.path.dirname(full), exist_ok=True)
                open(full, "w").close()
            ROOT = tmp
            try:
                found = sorted(os.path.relpath(p, tmp) for p in _change_prose_files())
            finally:
                ROOT = saved
        self.assertEqual(found, ["openspec/changes/c/proposal.md", "openspec/changes/c/specs/x/spec.md"])


if __name__ == "__main__":
    unittest.main()
