import unittest
from unittest.mock import Mock, patch

import manage


class IssueTests(unittest.TestCase):
    def test_issue_uses_acl_scalar_and_validates_before_saving(self):
        auth = {
            "policies": [manage.POLICY],
            "renewable": False,
            "orphan": False,
            "lease_duration": 28800,
            "client_token": "test-only",
            "accessor": "test-accessor",
        }
        with (
            patch.object(manage, "operator_token", return_value="test-operator"),
            patch.object(manage, "call") as call,
            patch.object(manage, "save") as save,
        ):
            call.return_value = Mock(json=lambda: {"auth": auth})
            self.assertEqual(manage.issue()["ttl_seconds"], 28800)
            self.assertEqual(call.call_args.args[2]["policies"], manage.POLICY)
            self.assertEqual(save.call_count, 2)
            for change in [{"policies": ["root"]}, {"renewable": True}, {"orphan": True}, {"lease_duration": 28801}]:
                call.return_value = Mock(json=lambda change=change: {"auth": {**auth, **change}})
                save.reset_mock()
                with self.assertRaises(RuntimeError):
                    manage.issue()
                save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
