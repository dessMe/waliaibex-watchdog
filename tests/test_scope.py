# Tests for scope enforcement. These verify that out-of-scope requests
# are refused before they leave the process.

import pytest                                         # Framework.
from agentcore.scope import Scope                     # The scope object.
from agentcore.errors import PolicyViolation          # Expected exception.


def test_in_scope_exact():
    # Exact hostname match is allowed.
    s = Scope(in_scope=["example.com"])
    s.check_url("https://example.com/")               # no exception


def test_in_scope_subdomain():
    # Subdomain of an in-scope host is allowed when allow_subdomains is on.
    s = Scope(in_scope=["example.com"], allow_subdomains=True)
    s.check_url("https://api.example.com/v1")


def test_subdomain_disabled():
    # With allow_subdomains off, only the exact host is allowed.
    s = Scope(in_scope=["example.com"], allow_subdomains=False)
    with pytest.raises(PolicyViolation):
        s.check_url("https://api.example.com/")


def test_out_of_scope_wins():
    # A host that is both in-scope and out-of-scope is rejected.
    # Out-of-scope always wins.
    s = Scope(in_scope=["example.com"], out_of_scope=["admin.example.com"])
    with pytest.raises(PolicyViolation):
        s.check_url("https://admin.example.com/")


def test_unknown_host():
    # A host not mentioned anywhere is rejected.
    s = Scope(in_scope=["example.com"])
    with pytest.raises(PolicyViolation):
        s.check_url("https://evil.org/")


def test_empty_scope_rejects_all():
    # With no in-scope entries, everything is rejected. This is the
    # safe default: an empty scope means "no targets defined."
    s = Scope()
    with pytest.raises(PolicyViolation):
        s.check_url("https://anything.com/")


def test_method_restriction():
    # POST is not in the default allowed methods. Must be rejected.
    s = Scope(in_scope=["example.com"])
    with pytest.raises(PolicyViolation):
        s.check_url("https://example.com/", method="POST")


def test_method_allowed():
    # Explicitly allow POST, then confirm it passes.
    s = Scope(in_scope=["example.com"], allowed_methods={"GET", "POST"})
    s.check_url("https://example.com/", method="POST")


def test_wildcard_prefix():
    # "*.example.com" in the scope file behaves the same as "example.com"
    # when allow_subdomains is on.
    s = Scope(in_scope=["*.example.com"])
    s.check_url("https://api.example.com/")
