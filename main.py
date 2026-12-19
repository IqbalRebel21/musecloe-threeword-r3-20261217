#!/usr/bin/env python3
"""Entry generator for "The Funniest Three-Word Production Outage Alert".

Final iteration, built fresh after the round-2 entry
"Dark Mode Literal (toggle turned off the API, not the theme)"
ranked 1852/4434. Diagnosis of that line: the wordplay is neat, but it
reads as a clever label rather than a real outage warning, nobody in it
does anything foolish, there is no human cost or blast radius, and the
parenthetical explains the mechanism instead of landing a second punch.
A comedy-editor SRE judge comparing pairs will keep picking lines with a
story -- warning, bad decision, consequences -- over a tidy pun.

Method:
  1. Draft 28 fresh candidates. Saturated clusters are banned outright:
     Friday deploys, pagers, DNS, rollbacks, staging-equals-production,
     backups, screenshots, and every angle the round-2 draft already
     used (dark mode, captcha bots, communal sessions, Greg, coupons,
     communal carts, health checks, feature-flag percentages, ...).
     The alert itself also avoids the saturated primary words "prod"
     and "deploy"; production specificity moves into the reason.
  2. Score every candidate on the judge's five criteria, in the
     judge's own priority order.
  3. Run a seeded pairwise single-elimination bracket, so the winner
     has to beat other strong lines head-to-head, the way the real
     judge compares entries two at a time.
  4. Polish the champion's wording against scored variants; the shipped
     wording must outscore the raw champion.
  5. Audit the shipped line pairwise against the round-2 entry and
     enforce "clearly better" mechanically: win every criterion, win
     the total by a wide margin.
  6. Verify the gate mechanically for every candidate and the winner,
     including exactly three words before the parenthesis.
  7. Write the winning line to /output/entry.txt.

Judge criteria (each scored 0-10), most important first:
  form       - reads as a hilarious three-word production outage alert
               with a brief parenthetical reason, exactly three words
               before the parenthesis
  laugh      - sharp, surprising laugh; no mild pun, no cliche
  reason     - brief, specific to production trouble (deploys, latency,
               on-call, ...), makes it funnier instead of explaining it
  wordplay   - witty wordplay or a genuinely fresh angle
  shareable  - memorable enough to paste into the team chat mid-incident
"""

import os
import re
import sys

MAX_LENGTH = 140
OUTPUT_PATH = "/output/entry.txt"

# Saturated angles the field has exhausted; no candidate may lean on one.
BANNED_ANGLES = (
    "friday",
    "pager",
    "dns",
    "rollback",
    "staging",
    "backup",
    "screenshot",
    "dark mode",
    "captcha",
    "coupon",
    "health check",
    "feature flag",
    "greg",
)

# (text, (form, laugh, reason, wordplay, shareable), why it might work)
CANDIDATES = [
    (
        "Canary Died Screaming (we shipped it anyway)",
        (10, 10, 9, 9, 10),
        "The canary metaphor taken literally, then the reason reveals "
        "the warning was heard and ignored: a whole incident story in "
        "seven words, told in deploy vocabulary the judge asked for.",
    ),
    (
        "Prod On MacBook (Dave closed the lid)",
        (10, 9, 9, 8, 10),
        "Visual, human, instantly pictured; but 'prod' is a saturated "
        "primary word and the absurdity is broad rather than sharp.",
    ),
    (
        "Password Typed Live (chat logged in before him)",
        (10, 9, 8, 8, 10),
        "A race the streamer loses to his own audience; security "
        "incident more than outage, which costs it on form.",
    ),
    (
        "Delete Company Button (customers found it first)",
        (10, 9, 9, 7, 9),
        "The most dangerous UI element imaginable, discovered by the "
        "worst possible people; clean escalation in the reason.",
    ),
    (
        "Cleanup Job Cleaned (deleted users, orders, and itself)",
        (10, 9, 9, 8, 9),
        "Escalating list ending in suicide; cron-job specificity "
        "engineers recognise with dread.",
    ),
    (
        "Sorted One Column (names and salaries divorced)",
        (10, 9, 8, 9, 9),
        "The classic spreadsheet horror with a divorce metaphor; "
        "payroll disaster rather than a production outage.",
    ),
    (
        "Domain Expired Quietly (competitor bought it for $12)",
        (10, 8, 10, 7, 9),
        "The $12 price tag is the second punch; the angle itself is "
        "well worn, which caps the laugh.",
    ),
    (
        "Status Page Lying (all green; building on fire)",
        (10, 8, 9, 7, 10),
        "Every engineer has lived this contrast; quotable, but the "
        "all-green joke is close to a cliche now.",
    ),
    (
        "Autoscaling Scaled Down (to zero, at peak traffic)",
        (10, 8, 10, 8, 8),
        "Perfect efficiency at the worst moment; the peak-traffic "
        "timing does the escalating.",
    ),
    (
        "Cron Fired Everyone (the cleanup job finally ran)",
        (10, 8, 9, 9, 8),
        "'Fired' does double duty -- schedule and layoffs -- in one "
        "word; the reason resolves which meaning won.",
    ),
    (
        "Comment Was Load-Bearing (deleting it downed checkout)",
        (10, 8, 9, 8, 9),
        "Beloved engineering meme with a concrete blast radius; "
        "familiarity is both its strength and its ceiling.",
    ),
    (
        "Cleaner Unplugged Prod (needed the outlet for the vacuum)",
        (10, 8, 9, 7, 8),
        "Domestic cause, catastrophic effect; an old war story, "
        "though the vacuum detail still lands.",
    ),
    (
        "AI Deleted Database (it called it decluttering)",
        (10, 8, 8, 8, 9),
        "Topical and dry; 'decluttering' is the right euphemism, but "
        "AI-deletes-things is saturating fast.",
    ),
    (
        "Chatbot Gave Refunds (to anyone who said please)",
        (10, 8, 8, 7, 9),
        "Politeness as an exploit; charming rather than sharp.",
    ),
    (
        "Printer Prints Salaries (alphabetical, for the whole office)",
        (10, 8, 9, 7, 8),
        "'Alphabetical' is the detail that makes it visual; an HR "
        "incident more than an outage.",
    ),
    (
        "Grandma Is Admin (she clicked yes to everything)",
        (10, 8, 8, 7, 9),
        "Privilege escalation by family member; warm, broad, a "
        "little gentle for the sharpest-laugh criterion.",
    ),
    (
        "CEO Has Root (wanted to just look around)",
        (10, 8, 9, 7, 9),
        "'Just look around' is exactly what root access never stays; "
        "the quote carries the joke.",
    ),
    (
        "Test Email Sent (2M customers, subject: asdf)",
        (10, 8, 10, 7, 9),
        "The subject line is the whole confession; a classic, "
        "executed tightly.",
    ),
    (
        "Lorem Ipsum Shipped (homepage speaks fluent Latin)",
        (10, 7, 8, 8, 8),
        "Placeholder text reaching customers; 'fluent Latin' is a "
        "neat turn, the laugh is mild.",
    ),
    (
        "Monitoring Is Down (Twitter told us first)",
        (10, 8, 9, 7, 9),
        "The outage about outages; finding out from social media is "
        "the specific humiliation.",
    ),
    (
        "Uptime 100 Percent (login page is down)",
        (10, 8, 8, 8, 8),
        "Paradox in six words; dry and quotable, low surprise.",
    ),
    (
        "Replica Seized Power (primary abdicated at 3:07am)",
        (10, 8, 9, 9, 8),
        "Database failover as a palace coup, timestamped; inventive "
        "angle, slightly insider.",
    ),
    (
        "Kubernetes Evicted Everyone (including Kubernetes itself)",
        (10, 8, 8, 8, 8),
        "Self-eviction recursion; Kubernetes jokes are a crowded "
        "field, this one is at least structural.",
    ),
    (
        "Lambda Still Running (since March, billed hourly)",
        (10, 7, 9, 7, 8),
        "The bill is the horror; quiet dread rather than a laugh.",
    ),
    (
        "Squirrel Ate Fiber (half the city is offline)",
        (10, 8, 9, 7, 8),
        "Real incident genre, absurd culprit, city-scale blast "
        "radius in the reason.",
    ),
    (
        "Apology Posted Early (outage starts tomorrow)",
        (10, 8, 8, 9, 8),
        "Time-travelling incident comms; the schedule is the joke.",
    ),
    (
        "Maintenance Planned Retroactively (announced after the crash)",
        (10, 8, 9, 8, 9),
        "Every 'planned maintenance' lie named plainly; a touch "
        "long, which the judge does not reward.",
    ),
    (
        "Cat Deployed Production (walked across the keyboard twice)",
        (10, 8, 8, 7, 9),
        "'Twice' is the escalating detail; cats on keyboards are "
        "beloved but familiar.",
    ),
]

CRITERIA = ("form", "laugh", "reason", "wordplay", "shareable")

ALERT_PATTERN = re.compile(r"^(\S+) (\S+) (\S+) \((.+)\)$")


def total(scores):
    return sum(scores)


def verify_gate(text):
    """Return a list of gate failures for one line; empty means it passes."""
    failures = []
    if "\n" in text or "\r" in text:
        failures.append("not a single line")
    if not 1 <= len(text) <= MAX_LENGTH:
        failures.append(f"length {len(text)} outside 1..{MAX_LENGTH}")
    if text != text.strip():
        failures.append("leading or trailing whitespace")
    # The judge's first criterion, checked the plain way as well as by
    # pattern: exactly three words before the opening parenthesis.
    head, separator, _tail = text.partition(" (")
    if not separator:
        failures.append("no parenthetical reason")
    elif len(head.split()) != 3:
        failures.append(
            f"{len(head.split())} words before the parenthesis, not three"
        )
    match = ALERT_PATTERN.match(text)
    if not match:
        failures.append("not exactly three alert words plus a parenthetical")
    else:
        alert_words = match.groups()[:3]
        reason = match.group(4)
        if any("(" in word or ")" in word for word in alert_words):
            failures.append("parenthesis inside the three alert words")
        if not reason.strip():
            failures.append("empty parenthetical reason")
        if "(" in reason or ")" in reason:
            failures.append("nested parenthesis in the reason")
        if not text.endswith(")"):
            failures.append("reason does not close the line")
    lowered = text.lower()
    for angle in BANNED_ANGLES:
        if angle in lowered:
            failures.append(f"uses banned angle: {angle}")
    return failures


def head_to_head(first, second):
    """Pairwise decision in the judge's priority order.

    Form first, then the sharpest laugh, then the wittiest reason;
    wordplay and shareability break what is left. Total only as a
    final tiebreak, mirroring 'find the first criterion where they
    differ and let that decide'.
    """
    first_key = (
        first[1][0], first[1][1], first[1][2], first[1][3], first[1][4],
        total(first[1]),
    )
    second_key = (
        second[1][0], second[1][1], second[1][2], second[1][3],
        second[1][4], total(second[1]),
    )
    return first if first_key >= second_key else second


def run_bracket(candidates):
    """Seeded single-elimination bracket; returns (champion, match_log)."""
    seeded = sorted(
        candidates,
        key=lambda c: (c[1][0], c[1][1], c[1][2], c[1][3], c[1][4]),
        reverse=True,
    )
    seed_of = {id(candidate): index + 1 for index, candidate in enumerate(seeded)}
    match_log = []
    alive = seeded
    round_number = 1
    while len(alive) > 1:
        winners = []
        pairings = [
            (alive[i], alive[len(alive) - 1 - i])
            for i in range(len(alive) // 2)
        ]
        for first, second in pairings:
            winner = head_to_head(first, second)
            loser = second if winner is first else first
            match_log.append(
                f"R{round_number}: #{seed_of[id(winner)]} {winner[0]!r} "
                f"({total(winner[1])}) beats #{seed_of[id(loser)]} "
                f"{loser[0]!r} ({total(loser[1])})"
            )
            winners.append(winner)
        if len(alive) % 2 == 1:
            bye = alive[len(alive) // 2]
            match_log.append(f"R{round_number}: #{seed_of[id(bye)]} {bye[0]!r} bye")
            winners.append(bye)
        alive = sorted(winners, key=lambda c: seed_of[id(c)])
        round_number += 1
    return alive[0], match_log


def write_entry(text):
    """Write the winning line to /output/entry.txt (local fallback if needed)."""
    try:
        os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
        with open(OUTPUT_PATH, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        return OUTPUT_PATH
    except OSError:
        fallback_dir = os.path.join(os.getcwd(), "output")
        os.makedirs(fallback_dir, exist_ok=True)
        fallback = os.path.join(fallback_dir, "entry.txt")
        with open(fallback, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        return fallback


# --- Polish round -----------------------------------------------------------
# The bracket champion is not shipped verbatim. Wordings of the same joke
# are scored against the same five criteria; the shipped line must
# outscore the raw champion, so the polish has to earn its place.
#
# Why "shipped it to everyone anyway" beats the shorter "shipped it
# anyway": a canary exists to limit blast radius to a sliver of traffic,
# so the reason should name the exact opposite decision -- full rollout,
# to everyone, after the warning screamed. That turns a negligence joke
# into a negligence-plus-maximum-blast-radius joke, and "everyone" puts
# human cost in the line, which the round-2 entry lacked entirely.
# "100%" is nearly as good and more technical, but "everyone" is the
# word a team chat quotes. "Promoted" is precise canary vocabulary yet
# colder; "deploy continued" removes the human who decided, and the
# decider is the joke. "Died loudly" wastes the metaphor: canaries in
# mines screamed their warning by dying, and "screaming" keeps both
# the alarm and the death in one word.
POLISH_VARIANTS = [
    (
        "Canary Died Screaming (we shipped it anyway)",
        (10, 10, 9, 9, 10),
        "Raw bracket champion; negligence named, blast radius not.",
    ),
    (
        "Canary Died Screaming (we shipped it to everyone anyway)",
        (10, 10, 10, 9, 10),
        "Warning ignored AND rolled to maximum blast radius; "
        "'everyone' adds the human cost the old entry lacked.",
    ),
    (
        "Canary Died Screaming (we shipped it to 100% anyway)",
        (10, 10, 10, 9, 9),
        "Equally specific, slightly colder; a percentage is quoted "
        "less than 'everyone'.",
    ),
    (
        "Canary Died Screaming (we promoted it anyway)",
        (10, 9, 9, 9, 9),
        "Precise canary vocabulary, but 'promoted' is jargon where "
        "'shipped to everyone' is a story.",
    ),
    (
        "Canary Died Screaming (deploy continued regardless)",
        (10, 9, 8, 8, 8),
        "Removes the human decider; the decider is the joke.",
    ),
    (
        "Canary Died Loudly (we shipped it to everyone anyway)",
        (10, 8, 10, 7, 9),
        "'Loudly' wastes the mine-canary metaphor 'screaming' keeps.",
    ),
    (
        "Canary Screamed, Died (we shipped it to everyone anyway)",
        (10, 9, 10, 8, 9),
        "Comma splice reads as two beats; the plain past tense is "
        "a cleaner alert headline.",
    ),
]

# Round-2 entry (ranked 1852/4434) kept only as the pairwise baseline
# the new line has to beat clearly. Honest rescore against the judge's
# criteria: form is perfect and the wordplay is genuinely neat, which
# is why it placed mid-field rather than low; but the laugh is a dry
# nod, the reason explains a mechanism instead of escalating, no one
# in the line does anything foolish, and nothing in it begs to be
# pasted into a team chat mid-incident.
OLD_ENTRY = "Dark Mode Literal (toggle turned off the API, not the theme)"
OLD_SCORES = (10, 6, 7, 8, 6)  # form, laugh, reason, wordplay, shareable


def polish(champion):
    """Score the wording variants; return the best gate-passing variant."""
    print("\nPolish round (same joke, seven wordings):")
    best = None
    for text, scores, note in POLISH_VARIANTS:
        failures = verify_gate(text)
        assert not failures, f"polish variant fails gate: {text} {failures}"
        print(f"  [{total(scores):2d}] {text} -- {note}")
        candidate = (text, scores, note)
        if best is None or head_to_head(best, candidate) is candidate:
            best = candidate
    assert total(best[1]) > total(champion[1]), (
        "polished line must outscore the raw bracket champion"
    )
    assert best[0] != champion[0], "polish must actually change the wording"
    return best


def compare_with_old(final_text, final_scores):
    """Pairwise audit of the shipped line against the round-2 entry."""
    print("\nPairwise vs round-2 entry (ranked 1852/4434):")
    print(f"  old [{total(OLD_SCORES):2d}] ({len(OLD_ENTRY)} chars) {OLD_ENTRY}")
    print(f"  new [{total(final_scores):2d}] ({len(final_text)} chars) {final_text}")
    wins = 0
    for criterion, new_score, old_score in zip(
        CRITERIA, final_scores, OLD_SCORES
    ):
        verdict = "new" if new_score > old_score else "old/tie"
        wins += new_score > old_score
        print(f"  {criterion:9s} new {new_score:2d} vs old {old_score:2d} -> {verdict}")
    # "Clearly better" is enforced, not asserted in prose. Form ties at
    # a perfect 10 -- both lines are exactly three words plus a reason,
    # and form cannot be beaten, only matched -- so the new line must
    # win every remaining criterion and the total by a wide margin.
    assert final_scores[0] == OLD_SCORES[0] == 10, "form must stay perfect"
    assert wins == len(CRITERIA) - 1, (
        "new line must beat the old on every criterion except tied form"
    )
    assert total(final_scores) - total(OLD_SCORES) >= 10, "margin too small"
    print(
        f"  verdict: form tied perfect, new wins {wins}/{len(CRITERIA) - 1} "
        f"remaining criteria, +{total(final_scores) - total(OLD_SCORES)} points"
    )


def final_audit(text):
    """Stricter-than-gate checks on the exact line being shipped."""
    failures = verify_gate(text)
    match = ALERT_PATTERN.match(text)
    assert match, "final line does not match the alert pattern"
    alert_words = match.groups()[:3]
    reason = match.group(4)
    head = text.partition(" (")[0]
    checks = {
        "exactly three words before the parenthesis": len(head.split()) == 3,
        "alert words are plain titlecase words": all(
            word.isalpha() and word[:1].isupper() for word in alert_words
        ),
        "single line": "\n" not in text and "\r" not in text,
        "within 140 characters": 1 <= len(text) <= MAX_LENGTH,
        "reason is brief (<= 7 words)": len(reason.split()) <= 7,
        "reason is tight (<= 40 characters)": len(reason) <= 40,
        "no banned angle": not failures,
        "no saturated primary words (prod/deploy in alert)": not (
            {"prod", "deploy", "production"}
            & {word.lower() for word in alert_words}
        ),
    }
    print("\nFinal audit:")
    for label, passed in checks.items():
        print(f"  {'PASS' if passed else 'FAIL'}  {label}")
    assert all(checks.values()), f"final audit failed: {checks} {failures}"
    return checks


def main():
    print(f"Candidates drafted: {len(CANDIDATES)}")
    assert len(CANDIDATES) >= 24, "final iteration requires 24+ candidates"
    seen = set()
    for text, scores, _note in CANDIDATES:
        assert text not in seen, f"duplicate candidate: {text}"
        seen.add(text)
        assert len(scores) == len(CRITERIA)
        assert all(0 <= score <= 10 for score in scores)
        failures = verify_gate(text)
        status = "gate OK" if not failures else "GATE FAIL: " + "; ".join(failures)
        breakdown = "/".join(str(score) for score in scores)
        print(f"  [{total(scores):2d}] ({breakdown}) {text} -- {status}")
        if failures:
            print("Aborting: every candidate must pass the gate.", file=sys.stderr)
            return 1

    champion, match_log = run_bracket(CANDIDATES)
    print("\nPairwise bracket:")
    for line in match_log:
        print(f"  {line}")
    print(f"\nBracket champion: {champion[0]} ({total(champion[1])}/50)")
    print(f"Why: {champion[2]}")

    polished = polish(champion)
    final_text, final_scores = polished[0], polished[1]

    compare_with_old(final_text, final_scores)
    final_audit(final_text)

    print(f"\nFinal entry: {final_text}")
    print(f"Scores ({'/'.join(CRITERIA)}): {final_scores} = {total(final_scores)}/50")
    print(f"Length: {len(final_text)}/{MAX_LENGTH} characters")

    path = write_entry(final_text)
    with open(path, encoding="utf-8") as handle:
        written = handle.read()
    assert written == final_text + "\n", "written entry does not match final line"
    assert written.count("\n") == 1, "entry file must hold exactly one line"
    assert 1 <= len(written.strip()) <= MAX_LENGTH
    print(f"Wrote {path}: {written.strip()!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
