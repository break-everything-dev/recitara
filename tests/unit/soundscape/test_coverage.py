"""How much of what a language model asks for does the library have?

The first list is everything a model asked for in "The Canterville Ghost", the second all
that Recitara asks for when it reads by rules, without a model. The third is what the
staples of nineteenth-century and adventure fiction would make a model ask for. Each line
says what may answer. Run with ``-s`` to read the report.
"""

import re

import pytest

from recitara.soundscape.catalogue import RecordingShop, load_catalogue
from recitara.soundscape.library import MatchingLibrary
from recitara.soundscape.shelf import Shelf
from recitara.soundscape.synth import synthetic_sounds

CANTERVILLE = """
bed   horse-drawn carriage on country road       | horse-carriage|horse-cab
bed   quiet woodland birds, summer evening       | birds-forest|blackbird
bed   rain on windows                            | rain-.*window
bed   crickets outside, quiet summer night       | crickets
bed   faint wind through old stone walls         | draught
bed   storm wind and rain on windows             | rain-gusting|wind-storm.*rain|rain.*wind-storm
bed   grandfather clock ticking slowly           | clock-grandfather
bed   autumn wind in trees outside               | wind-in-leaves|rustling-leaves
bed   quiet night, light breeze in trees         | wind-in-leaves|rustling-leaves
bed   spring birdsong, light breeze in pines     | birds
event wood pigeon cooing                         | pigeon-wood|doves
event big raindrops falling on leaves            | rain-light|rain
event brisk scrubbing on wooden floor            | scrubbing
event loud crack of thunder                      | thunder
event storm wind and rain on windows             | rain|wind-storm
event heavy chains clanking, coming nearer       | chain
event glass bottle smashing on floor             | glass-breaking
event hollow ghostly groan in corridor           | ghost-groaning|ghost-moaning
event door flung open                            | panel-banging-open|door
event pillow whooshing through the air           | whoosh-soft
event suit of armour crashing onto stone         | metal-crash|armour-crash
event demonic laugh echoing in vaulted hall      | laugh-evil
event deep hollow ghostly groan                  | ghost-groaning|ghost-moaning
event old clock striking midnight                | clock-stroke|clock-striking$
event raven croaking                             | crow
event man snoring steadily, distant              | snoring
event distant dog baying at night                | hound-baying
event ghostly wail of terror                     | ghost-wailing
event distant rooster crowing once               | rooster
event big splash of falling water                | splash|bucket
event boys giggling, muffled by bedclothes       | children-giggling-muffled
event tiny hunting horns, faint and distant      | hunting-horns
event icy wind rushing through a cavern          | wind-storm-corridor|wind-howling|draught
event heavy wooden panel sliding shut            | panel-sliding-shut
event small household bell ringing               | hand-bell|table-bell
event pony galloping closer on road              | horse-galloping
event horses galloping away on road              | horse-galloping
event deep tower bell striking midnight          | church-bell-toll|church-bell$
event faint ethereal otherworldly music          | ethereal-music
event wooden panel banging open                  | panel-banging-open
event heavy oak door creaking open               | door
event horses and carriages moving off slowly     | horse-carriage|horse-cab
event nightingale singing at night               | nightingale|blackbird
"""

STAPLES = """
bed   howling wind on the moor at night          | wind|howling-wind
bed   gentle waves lapping on a pebble beach     | sea
bed   stormy sea, waves crashing on rocks        | sea-rough
bed   ship creaking at anchor, water lapping     | ship|boats
bed   wind in the rigging of a sailing ship      | wind.*ship|ship.*wind|flag
bed   busy tavern with chatter and clinking mugs | audience|crowd|tavern
bed   crackling log fire in a quiet study        | fire
bed   campfire crackling at night, crickets      | fire
bed   busy Victorian street with carriages       | horse-cab|carriage
bed   steam train rattling along the tracks      | train
bed   railway station with steam and crowds      | train|crowd
bed   dripping water in a dark cave              | cave
bed   damp dungeon, water dripping               | cave
bed   dense jungle at night with insects         | jungle
bed   farmyard with chickens and pigs            | hens|sheep
bed   sleigh bells jingling through the snow     | sleigh
bed   blizzard howling around a cabin            | wind
bed   heavy rain on a tin roof                   | rain
bed   light rain in the garden                   | rain
bed   rain drumming on canvas tent               | rain-on-tent
bed   river flowing gently                       | stream
bed   mountain stream                            | stream
bed   roaring waterfall                          | waterfall
bed   crowded marketplace                        | crowd
bed   ballroom, murmuring guests                 | audience|crowd
bed   courtroom murmuring                        | audience|crowd
bed   quiet library with a ticking clock         | clock
bed   empty cathedral, faint echo                | hall-tone
bed   graveyard at night, eerie wind             | eerie|wind
bed   abandoned house, creaking boards           | creak
bed   swamp at night with frogs                  | frogs
bed   seagulls over the harbour                  | gull|boats
bed   blacksmith hammering in the forge          | anvil
bed   battlefield with distant cannon            | cannon
bed   kettle simmering on the stove              | kettle
bed   quill scratching on parchment              | writing
bed   doves cooing in the rafters                | doves
bed   dawn chorus of birds                       | birds
bed   summer meadow with bees                    | bee|skylark|birds
bed   tense, ominous atmosphere                  | tense
bed   dreamy magical shimmer                     | magical|dreamy
event clock striking three                       | clock
event church bells tolling in the distance       | church-bell
event twelve strokes of the church clock         | church-bell
event knock at the door                          | door-knock
event three loud knocks on a heavy door          | door-knock
event door creaking open slowly                  | door-creak|hinge
event door slamming shut                         | door-slam|panel
event iron gate clanging shut                    | gate|door-dungeon
event key turning in a rusty lock                | lock
event dungeon door slamming                      | door
event stone slab grinding open                   | stone-scraping
event trunk lid slamming shut                    | chest
event footsteps on gravel                        | footsteps-gravel
event footsteps echoing down a stone corridor    | footsteps
event footsteps climbing wooden stairs           | footsteps-stairs
event boots crunching through snow               | footsteps-snow
event running footsteps                          | footsteps
event floorboard creaking overhead               | creak
event match being struck                         | match
event candle being blown out                     | candle
event pistol shot                                | gunshot
event volley of musket fire                      | gun
event distant cannon fire                        | cannon-distant
event swords clashing in a duel                  | sword-clash
event sword drawn from its scabbard              | sword-drawn
event whip cracking                              | whip
event horse neighing                             | horse-neighing
event horse and carriage pulling up outside      | horse
event hoofbeats approaching at a gallop          | horse-galloping
event wolf howling in the distance               | wolf
event pack of hounds baying                      | hound
event dog barking outside                        | dog
event cat meowing                                | cat
event owl hooting in the dark                    | owl
event crow cawing                                | crow
event cow mooing in the barn                     | cow
event pigs grunting                              | pigs
event geese honking                              | geese
event rats scurrying in the walls                | rats
event seagull crying overhead                    | gull
event wings flapping suddenly                    | wings
event twig snapping underfoot                    | twig
event branch cracking in the forest              | twig|tree
event tree crashing to the ground                | tree
event shovel digging into earth                  | digging
event axe chopping firewood                      | wood-chopping
event saw cutting through timber                 | sawing
event oars splashing in the water                | rowing
event body falling into deep water               | splash
event anchor chain rattling                      | chain
event sail flapping in the wind                  | flag|sail
event wine being poured into a glass             | pouring
event glasses clinking in a toast                | glasses
event plates and cutlery clattering              | dishes
event china cup breaking                         | glass-breaking|dishes
event coins jingling in a purse                  | coin
event page being turned                          | newspaper|parchment
event letter being torn open                     | paper-tearing|newspaper
event silk dress rustling                        | rustling-cloth
event curtains being drawn                       | curtain
event telephone ringing                          | telephone
event kettle whistling                           | kettle
event train whistle in the distance              | train-whistle
event explosion in the distance                  | cannon-distant|cannon
event crowd cheering                             | cheering
event polite applause                            | applause
event audience laughing                          | audience-laughing
event baby crying in the next room               | baby
event man coughing                               | cough
event witch cackling                             | cackle
event heavy thud upstairs                        | thud
event thunder rumbling far away                  | thunder
event sudden gust of wind                        | wind
event window rattling in the storm               | wind|rain
event heart pounding                             | heartbeat
event hailstones hammering on the window         | rain
event bucket being lowered into a well           | bucket|winch
"""

RULES = """
event thunder                                    | thunder
event rattling chains                            | chain
event footsteps                                  | footsteps
event creaking door                              | door-creak|hinge
event wood creaking                              | wood-creak|door-creaking-slow
event door slamming                              | door-slam|panel|door
event knocking on a door                         | door-knock
event church bell striking the hour              | church-bell
event clock striking the hour                    | clock-str
event church bell tolling                        | church-bell
event bell ringing                               | bell
event horse galloping                            | horse-galloping
event horse neighing                             | horse-neighing
event horse and carriage passing                 | horse-c
event owl hooting                                | owl
event crow cawing                                | crow
event gulls crying                               | gull
event rooster crowing                            | rooster
event dog barking in the distance                | dog
event wolf howling                               | wolf
event nightingale singing                        | nightingale
event twig snapping                              | twig
event heavy crash                                | ^crash
event glass breaking                             | glass-breaking
event gunshot                                    | gunshot
event splash in water                            | splash
event train whistle                              | train-whistle
event swords clashing                            | sword-clash
event applause                                   | applause
bed   heavy rain and wind                        | rain.*wind|wind.*rain|rain-gusting|storm
bed   rain and wind against the windows          | rain.*window|wind.*rain
bed   steady rain                                | rain
bed   rain on the windows                        | rain-.*window
bed   light rain                                 | light-rain|rain-light
bed   light rain on the windows                  | rain-.*window
bed   howling wind                               | wind
bed   wind howling around a house                | wind-howling
bed   fireplace crackling softly                 | fire
bed   murmuring crowd                            | crowd|audience
bed   clock ticking                              | clock
bed   crickets at night                          | crickets
bed   wind in the leaves of a forest             | wind-in-leaves|rustling-leaves
bed   birds in a forest                          | birds-forest
bed   waves breaking on the shore                | sea
bed   stream running over stones                 | stream
bed   birds in a garden                          | birds
bed   people in a busy street                    | crowd|horse-cab
bed   wind over open country                     | wind
bed   wind in the leaves of old trees            | wind-in-leaves|rustling-leaves
bed   murmuring crowd in a tavern                | crowd|audience
bed   water dripping in a cave                   | cave
"""

FLOOR = 0.95
"""Share of wishes that must find something fitting. Raise it when the library grows."""


@pytest.fixture(scope="module")
def library(tmp_path_factory: pytest.TempPathFactory) -> MatchingLibrary:
    folder = tmp_path_factory.mktemp("sounds")
    shelf = Shelf(folder)
    shop = RecordingShop(folder, shelf, allow_download=False)
    return MatchingLibrary([*shop.sounds(load_catalogue()), *synthetic_sounds(shelf)], shelf)


@pytest.mark.parametrize(
    ("book", "wishes", "floor"),
    [
        ("The Canterville Ghost", CANTERVILLE, 1.0),
        ("reading by rules", RULES, 1.0),
        ("staples of fiction", STAPLES, FLOOR),
    ],
)
def test_most_wishes_are_met(
    library: MatchingLibrary, book: str, wishes: str, floor: float
) -> None:
    lines = [line for line in wishes.splitlines() if line]
    unmet, wrong = [], []
    for line in lines:
        kind, wish, expected = re.fullmatch(r"(bed|event) +(.+?) +\| (.+)", line).groups()  # type: ignore[union-attr]
        parts = library.choose(wish, loop=kind == "bed")
        answer = "+".join(part.id.removeprefix("synthetic:") for part in parts)
        if not answer:
            unmet.append(f"{kind} {wish}")
        elif not re.search(expected, answer):
            wrong.append(f"{kind} {wish}: {answer}")
    found, fitting = 1 - len(unmet) / len(lines), 1 - len(unmet + wrong) / len(lines)
    print(f"\n{book}: {len(lines)} wishes, {found:.0%} find a sound, {fitting:.0%} a fitting one")
    print(*(f"  nothing: {wish}" for wish in unmet), *(f"  wrong: {w}" for w in wrong), sep="\n")
    assert fitting >= floor
