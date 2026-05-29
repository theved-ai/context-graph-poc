from cg.assemble.roles import RoleResolver


def test_org_member_is_comm():
    r = RoleResolver(comm_members={"alice"})
    assert r.resolve("alice").role == "comm_member"


def test_default_is_ext():
    r = RoleResolver(comm_members=set())
    assert r.resolve("zoe").role == "ext_member"


def test_bot_allowlist():
    r = RoleResolver(comm_members=set())
    assert r.resolve("github-actions[bot]").role == "bot"


def test_bot_via_type():
    r = RoleResolver(comm_members=set())
    assert r.resolve("some-bot", "Bot").role == "bot"


def test_label_overlay_internal_promotes():
    r = RoleResolver(comm_members=set())
    u = r.resolve("zoe")
    promoted = r.apply_label_overlay(u, ["internal"])
    assert promoted.role == "comm_member"


def test_label_overlay_external_demotes():
    r = RoleResolver(comm_members={"alice"})
    u = r.resolve("alice")
    demoted = r.apply_label_overlay(u, ["external"])
    assert demoted.role == "ext_member"
