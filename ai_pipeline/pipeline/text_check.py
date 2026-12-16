"""Finds obvious warnings in words: the donor's own, and any printed or written in the photo.

A match only ever sends a listing to a person. It can be a false alarm, such as "not spoiled".
"""

import re

_WARNINGS = re.compile(
    r"""
    \b(?:
        spoil(?:ed|t|ing|age|s)? | rot(?:s|ten|ting|ted)? | mou?ld(?:y|s)? | fung(?:us|al)
      | stale | rancid | slimy | decompos(?:ed|ing) | putrid | ferment(?:ed|ing)\s+smell
      | contaminated | infested | maggots? | worms? | insects? | cockroach(?:es)? | rodents?
      | expired | recalled | unsafe | inedible | food\s+poisoning
      | (?:past|after|beyond|crossed)\s+(?:its\s+|the\s+|their\s+)?
        (?:best[\s-]before|use[\s-]by|sell[\s-]by|expiry|expiration|date)
      | out\s+of\s+date
      | (?:gone|went|going|turned|turning|goes)\s+(?:bad|off|sour)
      | (?:smell(?:s|ing|ed)?|tast(?:e|es|ing|ed)|odou?r\s+is)\s+(?:\w+\s+){0,2}
        (?:bad|off|funny|weird|sour|strange|foul|odd)
      | (?:bad|foul|sour|weird|strange|off|funny)\s+(?:smell|odou?r|taste)
      | (?:do\s+not|don['’]?t|not\s+(?:safe|fit|good|ok|okay)\s+(?:to|for))\s+
        (?:eat|consume|(?:human\s+)?consumption|eating)
      | (?:left|kept|sat|sitting)\s+(?:out|outside)\s+(?:overnight|all\s+night|all\s+day)
      | not\s+(?:for|fit\s+for)\s+human\s+consumption
      | (?:animal|pet|cattle)\s+(?:feed|food)(?:\s+only)?
      | khar+aa?b | baa?si | sad[ai]\s+hu[aei]
    )\b
    | बासी | खराब | ख़राब | सड़ा | सड़ी | सड़े
    """,
    re.IGNORECASE | re.VERBOSE,
)


def find_warning(*texts: str | None) -> str | None:
    """Return the first warning phrase, or None."""
    for value in texts:
        if value and (match := _WARNINGS.search(value)):
            return " ".join(match.group().split())
    return None
