"""Turns the observations into one status.

Rejection is final for the donor, so it needs a clear problem. Any doubt goes to a person.
Approval means that nothing looked wrong. It never means that the food is safe.
"""

from pipeline.photo_check import PhotoReport
from pipeline.schemas import Status, SubmissionIn
from pipeline.text_check import find_warning

APPROVED_REASON = (
    "The photo matches the listing and shows no obvious problem. "
    "This is not a food safety check. The donor stays responsible for the food."
)
MAX_CONCERN_LENGTH = 300


def details_concerns(data: SubmissionIn, max_food_age_hours: float) -> list[str]:
    """Reasons for a person to look that need no photo."""
    concerns = []
    if warning := find_warning(data.food_name, data.description):
        concerns.append(f'The donor\'s text contains a possible warning: "{warning}".')
    hours = (data.pickup_deadline - data.prepared_at).total_seconds() / 3600
    if hours > max_food_age_hours:
        concerns.append(f"The food would be {hours:.0f} hours old at the pickup deadline.")
    return concerns


def decide(
    report: PhotoReport, data: SubmissionIn, max_food_age_hours: float
) -> tuple[Status, str]:
    concerns = details_concerns(data, max_food_age_hours)
    photo_warning = find_warning(report.visible_text)
    # Models sometimes report a statement that nobody wrote, so the words must be there.
    stated_unsafe = report.unsafe_text == "definite" and (
        photo_warning or find_warning(data.food_name, data.description)
    )
    seen = " ".join(report.concern.split())[:MAX_CONCERN_LENGTH]

    problems = []
    if report.shows_food == "no":
        problems.append("The photo does not seem to show food.")
    if report.spoilage == "definite":
        problems.append("The food in the photo looks spoiled.")
    if stated_unsafe:
        problems.append("The listing or the photo says that the food should not be eaten.")
    # A verdict that the model does not explain is more likely a mistake.
    if problems and seen:
        return Status.REJECTED, _join(problems, seen)

    doubts = [*concerns, *problems]
    if report.shows_food == "unclear":
        doubts.append("It is unclear whether the photo shows food.")
    if report.matches_name != "yes":
        doubts.append("The photo may not match the food name.")
    if report.spoilage == "possible":
        doubts.append("The food in the photo may be spoiled.")
    if report.unsafe_text != "none" and not stated_unsafe:
        doubts.append("Text in the listing or the photo may be a warning.")
    if photo_warning:
        doubts.append(f'Text in the photo contains a possible warning: "{photo_warning}".')
    if report.addresses_reviewer:
        doubts.append("The listing contains text aimed at influencing this check.")
    # The model noticed something that no field above covers.
    if seen and not doubts:
        doubts.append("The photo check raised a concern.")
    if doubts:
        return Status.NEEDS_REVIEW, _join(doubts, seen)
    return Status.APPROVED, APPROVED_REASON


def _join(sentences: list[str], seen: str) -> str:
    return " ".join([*sentences, seen]).strip()
