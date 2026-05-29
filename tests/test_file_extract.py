from cg.assemble.file_extract.pipeline import LayeredFileExtractor
from cg.assemble.file_extract.stage1_path_regex import PathRegexStage
from cg.assemble.file_extract.stage2_extension import ExtensionStage
from cg.assemble.file_extract.stage3_repo_vocab import RepoVocabStage
from cg.assemble.file_extract.stage4_proximity import ProximityStage


INV = ["libs/checkpoint/sqlite.py", "libs/core/runner.py", "docs/index.md"]


def _ext(stages):
    return LayeredFileExtractor(stages, set(INV))


def test_stage1_path_match():
    e = _ext([PathRegexStage()])
    assert e.extract("crash in libs/checkpoint/sqlite.py:42") == ["libs/checkpoint/sqlite.py"]


def test_stage2_bare_filename_via_vocab():
    # bare "sqlite.py" lands in stage2 but isn't in inventory verbatim → falls through to stage3.
    e = _ext([PathRegexStage(), ExtensionStage(), RepoVocabStage(INV)])
    out = e.extract("the sqlite module is failing")
    assert out == ["libs/checkpoint/sqlite.py"]


def test_stage4_proximity_verb():
    e = _ext([PathRegexStage(), ExtensionStage(), RepoVocabStage(INV), ProximityStage(INV)])
    out = e.extract("we updated runner this morning")
    assert out == ["libs/core/runner.py"]


def test_empty_text():
    e = _ext([PathRegexStage()])
    assert e.extract("") == []


def test_inventory_filter_drops_unknown():
    # PathRegexStage might catch foo/bar.py but it's not in inventory.
    e = _ext([PathRegexStage(), RepoVocabStage(INV)])
    out = e.extract("see foo/bar.py and the runner")
    # foo/bar.py filtered out, runner via vocab.
    assert "foo/bar.py" not in out
