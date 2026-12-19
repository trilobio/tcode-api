"""Generate and run a deck-slot (labware holder) calibration procedure, by probing."""

import logging
import pathlib
from typing import Iterable

import plac  # type: ignore [import-untyped]

import tcode_api.api as tc
from tcode_api.cli import (
    DEFAULT_SERVICER_URL,
    output_file_path_annotation,
    robot_serial_number_annotation,
    servicer_url_annotation,
)
from tcode_api.servicer import TCodeServicerClient
from tcode_api.utilities import generate_id

_logger = logging.getLogger(__name__)
_filename = pathlib.Path(__file__).stem


def prompt_deck_slot_name(choices: Iterable[str]) -> str:
    """Prompt user for deck slot name (labware holder name)."""
    choice_list = list(choices)
    while True:
        for i, slot_name in enumerate(choice_list, start=1):
            print(f"{i}. {slot_name}")
        print("q. Quit")
        ans = input("Select deck slot: ").lower().strip()
        if ans in ("q", "quit", "exit"):
            print("Exiting...")
            exit(0)
        try:
            index = int(ans) - 1
        except ValueError:
            print(f"Cannot case input to int: '{ans}'")
            continue

        try:
            return choice_list[index]
        except IndexError:
            print(f"Invalid selection: '{ans}'")
            continue


def normalize_deck_slot_name(deck_slot: str) -> str:
    """Normalize a deck slot identifier to the canonical 'DeckSlot_N' form."""
    raw = deck_slot.strip()
    if raw.isdigit():
        return f"DeckSlot_{int(raw)}"

    lower = raw.lower()
    if lower.startswith("deckslot_"):
        suffix = raw.split("_", 1)[1]
        if suffix.isdigit():
            return f"DeckSlot_{int(suffix)}"
        return f"DeckSlot_{suffix}"

    return raw


@plac.annotations(
    servicer_url=servicer_url_annotation,
    output_file_path=output_file_path_annotation,
    deck_slot=plac.Annotation(
        "Deck slot (labware holder) name, e.g. DeckSlot_1. If omitted, prompts interactively.",
        kind="option",
        abbrev="d",
    ),
    robot_sn=robot_serial_number_annotation,
)
def main(
    servicer_url: str = DEFAULT_SERVICER_URL,
    output_file_path: pathlib.Path | None = None,
    deck_slot: str | None = None,
    robot_sn: str | None = None,
) -> None:
    """Generate TCode script to calibrate a deck slot using CALIBRATE_LABWARE_HOLDER."""

    if deck_slot is None:
        deck_slot = prompt_deck_slot_name([f"DeckSlot_{i}" for i in range(1, 17)])
    else:
        deck_slot = normalize_deck_slot_name(deck_slot)

    name = f"Calibrate {deck_slot}"

    script = tc.TCodeScript.new(name=name, description=__doc__)

    # FLEET
    robot_id, tool_id = generate_id(), generate_id()
    script.commands.append(
        tc.ADD_ROBOT(id=robot_id, descriptor=tc.RobotDescriptor(serial_number=robot_sn))
    )
    script.commands.append(
        tc.ADD_TOOL(robot_id=robot_id, id=tool_id, descriptor=tc.ProbeDescriptor())
    )

    # ACTIONS
    script.commands.append(tc.SWAP_TO_TOOL(robot_id=robot_id, id=tool_id))
    script.commands.append(
        tc.CALIBRATE_LABWARE_HOLDER(
            robot_id=robot_id,
            location=tc.LocationAsLabwareHolder(
                robot_id=robot_id,
                labware_holder_name=deck_slot,
            ),
        )
    )
    script.commands.append(tc.RETURN_TOOL(robot_id=robot_id))

    if output_file_path is not None:
        with output_file_path.open("w") as f:
            script.write(f)

    client = TCodeServicerClient(servicer_url=servicer_url)
    client.run_script(script)


if __name__ == "__main__":
    plac.call(main)
