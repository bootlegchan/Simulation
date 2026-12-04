"""Emergent Micro-Credit, Peer-to-Peer Loans, and Debt Default Lawsuits.
Operates on closed-loop currency conservation without unbacked fiat minting.
"""
from dataclasses import dataclass, field
from enum import Enum
import uuid
from typing import Any, Dict, List, Optional

from src.configuration.settings import SettingsRegistry
from src.entities.npc import NPC

class LoanStatus(str, Enum):
    ACTIVE = "ACTIVE"
    REPAID = "REPAID"
    DEFAULTED = "DEFAULTED"
    LITIGATED = "LITIGATED"

    @classmethod
    def _missing_(cls, value: object) -> Any:
        if isinstance(value, str):
            normalized = value.upper()
            pseudo = str.__new__(cls, normalized)
            pseudo._value_ = normalized
            pseudo._name_ = normalized
            return pseudo
        return None

@dataclass
class LoanContract:
    loan_id: str
    lender_id: str
    borrower_id: str
    principal_gold: float
    interest_rate_daily: float
    created_tick: int
    due_tick: int
    grace_period_ticks: int = 2880
    amount_repaid_gold: float = 0.0
    status: LoanStatus = LoanStatus.ACTIVE
    last_payment_tick: int = 0

    @property
    def total_due(self) -> float:
        return round(self.principal_gold * (1.0 + self.interest_rate_daily), 2)

    @property
    def remaining_balance(self) -> float:
        return round(max(0.0, self.total_due - self.amount_repaid_gold), 2)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "loan_id": self.loan_id,
            "lender_id": self.lender_id,
            "borrower_id": self.borrower_id,
            "principal_gold": self.principal_gold,
            "interest_rate_daily": self.interest_rate_daily,
            "created_tick": self.created_tick,
            "due_tick": self.due_tick,
            "grace_period_ticks": self.grace_period_ticks,
            "amount_repaid_gold": self.amount_repaid_gold,
            "remaining_balance": self.remaining_balance,
            "status": self.status.value if hasattr(self.status, "value") else str(self.status),
            "last_payment_tick": self.last_payment_tick
        }

class MicroCreditEngine:
    """
    Central Peer-to-Peer Micro-Credit and Debt Enforcement Engine.
    Coordinates voluntary lending, interest payments, debt collection, and judicial default escalation.
    """
    _instance: Optional["MicroCreditEngine"] = None

    @classmethod
    def get_instance(cls) -> "MicroCreditEngine":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.active_loans: Dict[str, LoanContract] = {}
        self.historical_loans: List[LoanContract] = []
        self.total_loans_issued: int = 0
        self.total_loans_repaid: int = 0
        self.total_defaults_litigated: int = 0

    def clear(self) -> None:
        self.active_loans.clear()
        self.historical_loans.clear()
        self.total_loans_issued = 0
        self.total_loans_repaid = 0
        self.total_defaults_litigated = 0

    def get_system_config(self) -> Dict[str, Any]:
        return SettingsRegistry.get_instance().get("micro_credit").get("micro_credit", {})

    def get_debt_strain(self, borrower_id: str) -> float:
        """Calculates continuous debt pressure ratio for borrower."""
        total_debt = 0.0
        for loan in self.active_loans.values():
            if loan.borrower_id == borrower_id and loan.status in (LoanStatus.ACTIVE, LoanStatus.DEFAULTED):
                total_debt += loan.remaining_balance
        return round(min(30.0, total_debt * 0.8), 2)

    def evaluate_peer_loan_opportunity(
        self,
        lender: NPC,
        borrower: NPC,
        amount_gold: float,
        context: Any,
        current_tick: int
    ) -> Dict[str, Any]:
        """
        Evaluates and executes a closed-loop credit agreement between lender and borrower.
        Lender wealth transfers to borrower; loan contract is recorded.
        """
        cfg = self.get_system_config()
        if not cfg.get("enabled", True):
            return {"success": False, "reason": "Micro-credit system disabled."}

        min_lender_w = float(cfg.get("min_lender_wealth_gold", 50.0))
        max_borrower_w = float(cfg.get("max_borrower_wealth_gold", 20.0))
        min_trust = float(cfg.get("min_trust_threshold", 15.0))
        rate_daily = float(cfg.get("base_interest_rate_daily", 0.05))
        duration = int(cfg.get("loan_duration_ticks", 2880))

        if float(lender.wealth) < (min_lender_w + amount_gold):
            return {"success": False, "reason": f"Lender {lender.name} lacks sufficient liquidity buffer."}

        if float(borrower.wealth) > max_borrower_w:
            return {"success": False, "reason": f"Borrower {borrower.name} is not in financial strain."}

        # Check trust and opinion
        op_eng = context.get_service("directional_opinion_engine") if hasattr(context, "get_service") else None
        net_op = op_eng.get_net_opinion(lender.id, borrower.id, context=context) if op_eng else 20.0

        if net_op < min_trust:
            return {"success": False, "reason": f"Insufficient trust ({net_op:.1f} < {min_trust:.1f}) for credit extension."}

        # Closed-loop currency transfer
        lender.wealth = round(lender.wealth - amount_gold, 2)
        borrower.wealth = round(borrower.wealth + amount_gold, 2)

        loan_id = f"loan_{uuid.uuid4().hex[:8]}"
        contract = LoanContract(
            loan_id=loan_id,
            lender_id=lender.id,
            borrower_id=borrower.id,
            principal_gold=amount_gold,
            interest_rate_daily=rate_daily,
            created_tick=current_tick,
            due_tick=current_tick + duration,
            grace_period_ticks=int(cfg.get("default_grace_period_ticks", 2880)),
            last_payment_tick=current_tick
        )
        self.active_loans[loan_id] = contract
        self.total_loans_issued += 1

        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"
        lender.record_biographical_entry(
            current_tick, time_iso, "CREDIT_EXTENDED",
            f"Extended {amount_gold:.1f}g micro-credit loan to {borrower.name} at {rate_daily*100:.1f}% interest."
        )
        borrower.record_biographical_entry(
            current_tick, time_iso, "LOAN_RECEIVED",
            f"Received {amount_gold:.1f}g micro-credit loan from {lender.name}."
        )

        return {"success": True, "contract": contract.to_dict()}

    def evaluate_daily_credit_opportunities(self, context: Any, current_tick: int) -> int:
        """Identifies strained citizens (< 18.0g) and matches them with affluent lenders (>= 50.0g)."""
        if not hasattr(context, "npcs") or not context.npcs:
            return 0

        strained = [
            n for n in context.npcs.values()
            if getattr(n, "is_alive", True) and float(getattr(n, "wealth", 0.0)) < 18.0
            and not any(l.borrower_id == n.id for l in self.active_loans.values())
        ]
        if not strained:
            return 0

        lenders = [
            n for n in context.npcs.values()
            if getattr(n, "is_alive", True) and float(getattr(n, "wealth", 0.0)) >= 50.0
        ]
        if not lenders:
            return 0

        loans_issued_count = 0
        op_eng = context.get_service("directional_opinion_engine") if hasattr(context, "get_service") else None

        for borrower in strained:
            for lender in lenders:
                if lender.id == borrower.id:
                    continue
                net_op = op_eng.get_net_opinion(lender.id, borrower.id, context=context) if op_eng else 20.0
                if net_op >= 10.0:
                    loan_amount = min(12.0, round(lender.wealth * 0.10, 2))
                    res = self.evaluate_peer_loan_opportunity(lender, borrower, loan_amount, context, current_tick)
                    if res.get("success"):
                        loans_issued_count += 1
                        break

        return loans_issued_count

    def process_daily_repayments_and_defaults(self, context: Any, current_tick: int) -> Dict[str, Any]:
        billing_results = {"repaid_count": 0, "defaults_litigated": 0}
        if not hasattr(context, "npcs") or not context.npcs:
            return billing_results

        court_eng = context.get_service("arbitration_dispute_engine") if hasattr(context, "get_service") else None
        ep_eng = context.get_service("epistemic_engine") if hasattr(context, "get_service") else None
        time_iso = context.clock.current_virtual_time_iso if hasattr(context, "clock") and context.clock else f"Tick {current_tick}"

        # Daily peer-to-peer loan evaluation for liquidity-strained citizens
        self.evaluate_daily_credit_opportunities(context, current_tick)

        for loan_id in list(self.active_loans.keys()):
            loan = self.active_loans[loan_id]
            borrower = context.npcs.get(loan.borrower_id)
            lender = context.npcs.get(loan.lender_id)

            if not borrower or not getattr(borrower, "is_alive", True):
                # Borrower deceased: write off debt
                loan.status = LoanStatus.DEFAULTED
                self.historical_loans.append(loan)
                del self.active_loans[loan_id]
                continue

            rem_bal = loan.remaining_balance
            if rem_bal <= 0.0:
                loan.status = LoanStatus.REPAID
                self.total_loans_repaid += 1
                self.historical_loans.append(loan)
                del self.active_loans[loan_id]
                continue

            # 1. Attempt partial or full repayment if borrower has liquidity
            poverty_buffer = 8.0
            if borrower.wealth > poverty_buffer:
                avail = round(borrower.wealth - poverty_buffer, 2)
                pay_amount = min(rem_bal, avail)
                if pay_amount > 0.0:
                    borrower.wealth = round(borrower.wealth - pay_amount, 2)
                    loan.amount_repaid_gold = round(loan.amount_repaid_gold + pay_amount, 2)
                    loan.last_payment_tick = current_tick

                    if lender and getattr(lender, "is_alive", True):
                        lender.wealth = round(lender.wealth + pay_amount, 2)
                        lender.record_stat("career_earnings_gold", pay_amount)

                    borrower.record_biographical_entry(
                        current_tick, time_iso, "LOAN_REPAYMENT",
                        f"Paid {pay_amount:.1f}g loan installment towards remaining balance of {loan.remaining_balance:.1f}g."
                    )

                    if loan.remaining_balance <= 0.0:
                        loan.status = LoanStatus.REPAID
                        self.total_loans_repaid += 1
                        self.historical_loans.append(loan)
                        del self.active_loans[loan_id]
                        billing_results["repaid_count"] += 1
                        continue

            # 2. Check Overdue & Default DisputeCase Escalation
            if current_tick > (loan.due_tick + loan.grace_period_ticks):
                loan.status = LoanStatus.DEFAULTED
                self.total_defaults_litigated += 1

                # Emit epistemic evidence atom
                if ep_eng and lender:
                    atom = ep_eng.create_atom(
                        title=f"Debt Default Notice: {borrower.name}",
                        content=f"Borrower {borrower.name} defaulted on {loan.remaining_balance:.1f}g debt owed to {lender.name}.",
                        status="FACT",
                        visibility="PUBLIC_SETTLEMENT",
                        carrier_type="NOTE",
                        subject_id=borrower.id,
                        actor_id=lender.id,
                        location_id=lender.location_id,
                        created_tick=current_tick,
                        tags=["debt_default", "court_evidence", borrower.id.lower()]
                    )
                    ep_eng.impart_knowledge(lender, atom, current_tick, salience=1.0)

                # File civil dispute_case for judicial wage garnishment
                if court_eng and lender and hasattr(court_eng, "file_lawsuit"):
                    court_eng.file_lawsuit(
                        plaintiff=lender,
                        defendant=borrower,
                        lawsuit_type="COMMERCIAL_FRAUD_OR_USURY",
                        evidence_score=75.0,
                        context=context,
                        current_tick=current_tick
                    )

                self.historical_loans.append(loan)
                del self.active_loans[loan_id]
                billing_results["defaults_litigated"] += 1

        return billing_results