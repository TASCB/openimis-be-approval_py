from unittest import mock

from django.test import TestCase

from core.test_helpers import LogInHelper

from approval.models import ApprovalDecision, ApprovalFlow, ApprovalRequest, ApprovalStep, DecisionType, StepStatus
from approval.schema import _visible_requests

STEP_RIGHT = '999901'
OTHER_RIGHT = '999902'


def _rights(user, held):
    return mock.patch.object(type(user), 'has_perms', lambda self, perms, *a, **k: all(str(p) in held for p in perms))


class RequestVisibilityTest(TestCase):
    """Without the search right an approver still sees the requests they can act on, raised or decided."""

    @classmethod
    def setUpTestData(cls):
        cls.approver = LogInHelper().get_or_create_user_api(username='tst_appr_viewer')
        cls.other = LogInHelper().get_or_create_user_api()
        flow = ApprovalFlow(code='TST_VISIBILITY', name='Test', domain='test.Thing', config={})
        flow.save(username=cls.other.username)

        def request(right, requested_by, step_status=StepStatus.PENDING):
            req = ApprovalRequest(flow=flow, object_id=right, requested_by=requested_by)
            req.save(username=cls.other.username)
            step = ApprovalStep(approval_request=req, order=1, code='S1', required_right=right, status=step_status)
            step.save(username=cls.other.username)
            return req, step

        cls.actionable, _ = request(STEP_RIGHT, cls.other)
        cls.not_mine, _ = request(OTHER_RIGHT, cls.other)
        cls.raised, _ = request(OTHER_RIGHT, cls.approver)
        cls.decided, step = request(OTHER_RIGHT, cls.other, StepStatus.APPROVED)
        ApprovalDecision(step=step, approver=cls.approver, decision=DecisionType.APPROVED).save(
            username=cls.approver.username)

    def test_approver_without_search_right(self):
        with _rights(self.approver, {STEP_RIGHT}):
            ids = set(_visible_requests(self.approver).values_list('id', flat=True))
        self.assertIn(self.actionable.id, ids)
        self.assertIn(self.raised.id, ids)
        self.assertIn(self.decided.id, ids)
        self.assertNotIn(self.not_mine.id, ids)

    def test_search_right_sees_everything(self):
        with _rights(self.approver, {'240201'}):
            ids = set(_visible_requests(self.approver).values_list('id', flat=True))
        self.assertTrue({self.actionable.id, self.not_mine.id, self.raised.id, self.decided.id} <= ids)
