"""GT-02: strategic inference versus execution speed (CRP v1.0).

Three model variants. Analytic expected payoffs, verified by Monte Carlo and, for the V1
boundary, by symbolic algebra (sympy). Notation and derivations: docs/GT-02-results.md.

State theta in {G, B}, prior P(G) = pi.
  G: the coin attracts later demand. An entrant gains a if first in the queue,
     a - delta if second (delta is the speed premium, the price already pushed up by
     the faster entrant).
  B: the coin fails. An entrant loses b, or b + eps for the slower of two entrants in V3
     (exit race).
Signals are binary and symmetric: P(signal = h | G) = P(signal = l | B) = q.
F (fast) always executes before S (slow) when both enter. F's payoff does not depend on S:
we ignore S's later buy raising F's exit value, a positive externality noted as A5.
"""
import numpy as np

# ---------- analytic ----------

def u_informative(pi, q, gain, b):
    """Ex-ante payoff of 'enter iff own signal is h'."""
    return pi * q * gain - (1 - pi) * (1 - q) * b


def informative_is_optimal(pi, q, a, b):
    """Enter on h and stay out on l are both best responses (single-agent threshold)."""
    ph = pi * q / (pi * q + (1 - pi) * (1 - q))
    pl = pi * (1 - q) / (pi * (1 - q) + (1 - pi) * q)
    return ph * a - (1 - ph) * b > 0 and pl * a - (1 - pl) * b <= 0


def v1(pi, qF, qS, a, b, d):
    """V1: simultaneous decisions, conditionally independent signals, no observation.
    Both use informative strategies. Returns (U_F, U_S)."""
    UF = u_informative(pi, qF, a, b)
    US = pi * qS * (a - d * qF) - (1 - pi) * (1 - qS) * b
    return UF, US


def v1_boundary(pi, qF, qS, a, b):
    """delta* such that U_S > U_F iff delta < delta* (for qS > qF)."""
    return (qS - qF) * (pi * a + (1 - pi) * b) / (pi * qS * qF)


def v2(pi, qF, qS, a, b, d):
    """V2: S observes F's entry before acting (delay buys information). F uses its
    informative strategy. S best-responds per information cell. Returns (U_F, U_S, policy)."""
    UF = u_informative(pi, qF, a, b)
    cells = {}
    for s in 'hl':
        for f in ('in', 'out'):
            pS = qS if s == 'h' else 1 - qS            # P(s | G)
            pSB = 1 - qS if s == 'h' else qS           # P(s | B)
            pF = qF if f == 'in' else 1 - qF           # P(F action | G)
            pFB = 1 - qF if f == 'in' else qF
            gain = a - d if f == 'in' else a
            v = pi * pS * pF * gain - (1 - pi) * pSB * pFB * b
            cells[(s, f)] = v
    policy = {k: v > 0 for k, v in cells.items()}
    US = sum(max(0.0, v) for v in cells.values())
    return UF, US, policy


def v3(pi, qc, qp, a, b, d, eps):
    """V3: F sees only a common public signal c (precision qc). S sees c plus a private
    signal p (precision qp), conditionally independent given theta. F enters iff c = h,
    so F's action reveals nothing S lacks. Slow entrant pays delta on entry when F is in,
    and eps extra in B when both hold (exit race). Returns (U_F, U_S, policy)."""
    UF = u_informative(pi, qc, a, b)
    cells = {}
    for c in 'hl':
        for p in 'hl':
            gc = qc if c == 'h' else 1 - qc
            bc = 1 - qc if c == 'h' else qc
            gp = qp if p == 'h' else 1 - qp
            bp = 1 - qp if p == 'h' else qp
            Fin = c == 'h'
            gain = a - d if Fin else a
            loss = b + eps if Fin else b
            cells[(c, p)] = pi * gc * gp * gain - (1 - pi) * bc * bp * loss
    policy = {k: v > 0 for k, v in cells.items()}
    return UF, sum(max(0.0, v) for v in cells.values()), policy


def v3_contrarian_condition(pi, qc, qp, a, b):
    """S profits from the (c=l, p=h) cell, buying what the fast crowd rejected, iff
    LR_p > prior_odds_B * LR_c * b/a, with LR_x = q/(1-q)."""
    lhs = qp / (1 - qp)
    rhs = (1 - pi) / pi * qc / (1 - qc) * b / a
    return lhs, rhs, lhs > rhs

# ---------- Monte Carlo ----------

def mc(variant, n, seed, pi, a, b, d, eps=0.0, qF=None, qS=None, qc=None, qp=None, policy=None):
    rng = np.random.default_rng(seed)
    G = rng.random(n) < pi
    def sig(q):
        right = rng.random(n) < q
        return np.where(G, right, ~right)     # True = h
    if variant in ('v1', 'v2'):
        sF, sS = sig(qF), sig(qS)
        Fin = sF
        if variant == 'v1':
            Sin = sS
        else:
            Sin = np.zeros(n, bool)
            for (s, f), go in policy.items():
                if go:
                    Sin |= ((sS if s == 'h' else ~sS) & (Fin if f == 'in' else ~Fin))
        gainS = np.where(Fin, a - d, a)
        lossS = np.full(n, b)
    else:
        c, p = sig(qc), sig(qp)
        Fin = c
        Sin = np.zeros(n, bool)
        for (cc, pp), go in policy.items():
            if go:
                Sin |= ((c if cc == 'h' else ~c) & (p if pp == 'h' else ~p))
        gainS = np.where(Fin, a - d, a)
        lossS = np.where(Fin, b + eps, b)
    uF = np.where(Fin, np.where(G, a, -b), 0.0)
    uS = np.where(Sin, np.where(G, gainS, -lossS), 0.0)
    se = lambda x: x.std() / np.sqrt(n)
    return uF.mean(), uS.mean(), se(uF), se(uS)
