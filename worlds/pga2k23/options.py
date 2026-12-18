from dataclasses import dataclass

from Options import Choice, PerGameCommonOptions, Range


class Goal(Choice):
    """Win the playoff finale or win each of four distinct majors across seasons, or require both."""

    display_name = "Goal"
    option_win_fedex_cup = 0
    option_career_grand_slam = 1
    option_complete_both = 2
    default = 0


class Length(Choice):
    """Four, six or eight regular events plus playoffs. Slam always has four majors."""

    display_name = "Season Length"
    option_short = 0
    option_medium = 1
    option_full = 2
    default = 1


class Holes(Choice):
    """Front nine or full round."""

    display_name = "Holes Per Round"
    option_front_nine = 9
    option_full_round = 18
    default = 9


class Rounds(Range):
    """Rounds per event. Only the first round sends new checks."""

    display_name = "Rounds Per Tournament"
    range_start = 1
    range_end = 4
    default = 1


class Difficulty(Choice):
    """Easy and hard adjust each opponent by one stroke per three holes."""

    display_name = "Opponent Difficulty"
    option_easy = 0
    option_normal = 1
    option_hard = 2
    default = 1


class PlayoffChecks(Choice):
    """Whether the FedEx Cup playoff holes may hold useful items.

    FedEx St. Jude, the BMW Championship and the TOUR Championship only open after you make each cut, so a player
    who struggles can need several seasons to reach them. filler_only keeps progression and useful items out of
    those holes so nobody else in the multiworld waits on your standings. any_item lets them hold anything.
    Career Grand Slam has no playoffs, so this has no effect there."""

    display_name = "Playoff Checks"
    option_filler_only = 0
    option_any_item = 1
    default = 0


@dataclass
class GolfOptions(PerGameCommonOptions):
    goal: Goal
    season_length: Length
    holes_per_round: Holes
    rounds_per_tournament: Rounds
    opponent_difficulty: Difficulty
    playoff_checks: PlayoffChecks
