from services.gateway.modules.ingress.models.local_auth import LocalAuthorization as LocalAuthorization
from services.gateway.modules.ingress.models.receipt import IngressReceipt
from services.participants.modules.membership.models.membership import MembershipApplication
from services.switching.modules.operator.models.access import OperatorSession as OperatorSession
from services.switching.modules.payments.models.payments import Payment

metadata = [IngressReceipt.metadata, MembershipApplication.metadata, Payment.metadata]
