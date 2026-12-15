from dataclasses import replace
import unittest

from scripts.verify_invocation import Decision, Invocation, Rule, verify_invocation


class InvocationTests(unittest.TestCase):
    def setUp(self):
        self.rule = Rule(101, ".github/workflows/example.yml", "refs/heads/main",
                         "a" * 40, 202, "b" * 40, "schedule", 303, 303,
                         "sample", "preview")
        self.request = Invocation(**vars(self.rule), run_id=404, attempt=1)

    def verify(self, request=None, **kwargs):
        args = dict(invocation=self.request if request is None else request,
                    rules=(self.rule,), enabled=True,
                    observed_code_repository_id=202, observed_code_sha="b" * 40)
        args.update(kwargs)
        return verify_invocation(**args)

    def test_exact_match(self):
        self.assertEqual(self.verify(), Decision.ALLOW)

    def test_manual_explicit_rule(self):
        manual = replace(self.request, event="workflow_dispatch")
        self.assertEqual(self.verify(manual), Decision.DENY)
        self.assertEqual(self.verify(manual, rules=(replace(self.rule, event="workflow_dispatch"),)),
                         Decision.ALLOW)

    def test_stop_and_empty_policy(self):
        for enabled in (False, None, 1, "true"):
            self.assertEqual(self.verify(enabled=enabled), Decision.DENY)
        self.assertEqual(self.verify(rules=()), Decision.DENY)

    def test_wrong_identity(self):
        for field, value in (
            ("repository_id", 102), ("workflow_path", ".github/workflows/other.yml"),
            ("ref", "refs/heads/other"), ("workflow_sha", "c" * 40),
            ("code_repository_id", 203), ("code_sha", "c" * 40),
            ("actor_id", 304), ("triggering_actor_id", 304),
            ("task", "other"), ("mode", "publish"),
        ):
            with self.subTest(field=field):
                self.assertEqual(self.verify(replace(self.request, **{field: value})), Decision.DENY)

    def test_unsupported_events_even_if_listed(self):
        for event in ("pull_request", "pull_request_target", "workflow_run", "repository_dispatch", "push"):
            self.assertEqual(self.verify(replace(self.request, event=event),
                                         rules=(replace(self.rule, event=event),)), Decision.DENY)

    def test_rerun_and_invalid_identity(self):
        for field, value in (("attempt", 2), ("attempt", True), ("run_id", 0),
                             ("actor_id", True), ("repository_id", "101")):
            self.assertEqual(self.verify(replace(self.request, **{field: value})), Decision.DENY)

    def test_mutable_or_abbreviated_revision(self):
        for sha in ("main", "b" * 7, "B" * 40, ""):
            self.assertEqual(self.verify(replace(self.request, code_sha=sha),
                                         rules=(replace(self.rule, code_sha=sha),),
                                         observed_code_sha=sha), Decision.DENY)

    def test_independent_checkout_mismatch(self):
        self.assertEqual(self.verify(observed_code_sha="c" * 40), Decision.DENY)
        self.assertEqual(self.verify(observed_code_repository_id=203), Decision.DENY)

    def test_wrong_policy_shape(self):
        self.assertEqual(self.verify(rules=[self.rule]), Decision.DENY)
        self.assertEqual(self.verify(rules=(None,)), Decision.DENY)


if __name__ == "__main__":
    unittest.main()
