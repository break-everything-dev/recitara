"""What words mean, as far as sounds are concerned.

Each group lists words that ask for the same thing; its first word names the group. Which
table a group is in decides how much the word weighs when a description is compared with
the tags of a sound. To teach the library a synonym, add it here; nothing else changes.
"""

SOUNDS = """
rain rainfall raindrop rainstorm drizzle downpour shower cloudburst deluge
hail hailstone hailstorm sleet
thunder thunderclap thunderbolt lightning
storm tempest thunderstorm squall hurricane typhoon
wind windy gale gust breeze zephyr draught draft blizzard snowstorm blustery blow blew
leaf leaves foliage bough branch treetop undergrowth canopy
sea ocean wave surf breaker tide seaside billow swell
stream brook creek river rivulet beck rill weir fountain
waterfall cascade cataract
fire fireplace fireside hearth campfire bonfire flame blaze ember log
bird birdsong birdcall songbird sparrow robin thrush finch starling warbler
nightingale
blackbird
skylark lark
owl owlet
crow raven rook jackdaw
gull seagull
dove pigeon woodpigeon
nightjar
cricket grasshopper cicada katydid insect
bee bumblebee wasp hornet
frog toad
rat rats mouse mice rodent
dog hound mastiff terrier spaniel bloodhound
wolf wolves
cat kitten
rooster cockerel cockcrow cock
hen chicken poultry
pig hog swine piglet
duck goose geese
cow cattle ox oxen cows
sheep lamb goat ewe flock
horse pony mare stallion steed hoof hooves hoofbeat
carriage coach cart wagon waggon brougham hansom cab gig
train locomotive railway railroad
bell
windchime
sleigh sledge
horn bugle
crowd throng guest audience people multitude assembly
applause ovation
laugh laughter
giggle giggling chuckle titter snigger cackle
cheer hurrah
snore snoring
cough
baby infant
gun gunshot gunfire pistol rifle musket revolver shotgun
cannon artillery cannonade broadside
explosion blast detonation
heartbeat
footstep footfall tread step
clock timepiece
typewriter
telephone phone
"""
"""Things that can be heard by themselves."""

OBJECTS = """
door
gate
window windowpane pane casement
lock key bolt latch
chain fetter shackle manacle
stairs stair staircase stairway
kettle
cauldron pot saucepan
bucket pail
glass bottle crystal
sword rapier sabre blade dagger knife
whip
winch windlass capstan crank
paper page book parchment letter newspaper
pen quill pencil nib
ship boat vessel hull deck schooner galleon yacht
sail mast rigging halyard
oar
saw
hammer anvil blacksmith smith smithy forge
axe hatchet
shovel spade
armour armor breastplate gauntlet helmet
chest coffer trunk casket coffin
tent canvas tarpaulin
flag banner pennant
cloth pillow cushion blanket cloak curtain silk satin gown dress petticoat tapestry bedclothes
twig stick
coin money
plate dish crockery china cup saucer teacup cutlery spoon
water
match
wing
"""
"""Things that are silent until something happens to them."""

MATERIALS = """
wood wooden timber oak oaken floorboard board plank panel panelling wainscot wainscoting
furniture chair
metal iron steel brass bronze
stone cobble cobblestone pavement flagstone cobbled rock slab
gravel
snow
"""
"""What things are made of or happen upon. It colours a sound but does not make one."""

ACTIONS = """
creak squeak
groan
moan
slam bang fling flung
slide slid
knock rap
open
close shut
break broke broken shatter smash crash
strike struck stroke chime toll ring rang peal
tick ticktock
rattle clank clink jingle jangle clatter clack
rustle crumple crinkle
howl bay
wail keening
whoosh swoosh swish whizz
scrub scour brush polish sweep
scrape grind
roar
crackle pop snap crack
drip
flow babble trickle gurgle murmur ripple
splash plunge
walk pace
run gallop
trot canter clop clip
pour
write scratch scribble scrawl
turn
bark growl
cluck
honk quack
grunt oink
neigh whinny snort
fight clash duel
fall fell drop
thud thump
flap flutter
dig
hunt hunting hunter huntsman huntsmen chase
snuffed
scurry scamper scuttle
draw drawn drew unsheathe unsheathed scabbard sheath
tear tore torn rip
hoot screech
caw croak
coo
sing chirp warble twitter trill
buzz hum drone
whistle
bleat
moo lowing
purr
meow miaow mew
row paddle
chop
lap
boil simmer
rumble roll
patter pelt
"""
"""What things do. Alone they say little; with an object they say everything."""

PLACES = """
forest woodland grove copse thicket
garden park orchard lawn
meadow field countryside pasture grassland
moor moorland heath
beach shore coast seashore cliff strand
harbour harbor quay wharf dock pier port marina
farm farmyard barn stable barnyard
street lane alley road
station platform
church cathedral chapel abbey nave tower belfry steeple
jungle rainforest
churchyard graveyard cemetery tomb
hall ballroom corridor vaulted gallery passage castle palace manor
room library study parlour parlor chamber bedroom drawingroom diningroom nursery attic office
house home mansion cottage
cave cavern grotto dungeon crypt vault cellar tunnel catacomb
tavern inn pub alehouse restaurant bar cafe
market fair bazaar marketplace
prison gaol jail
party ball dinner banquet reception feast
theatre theater
battle battlefield war skirmish
swamp marsh bog pond
mountain hill valley
kitchen scullery
"""
"""Where we are. A place suggests a sound but does not insist on it."""

MOODS = """
eerie spooky ghostly haunted ghost uncanny sinister supernatural weird unearthly creepy spectral
tense tension suspense suspenseful ominous foreboding dread threatening fearful menace terror horror
dreamy dreamlike ethereal dream otherworldly heavenly angelic
demonic evil devilish diabolical satanic fiendish wicked witch
melancholy sorrowful mournful sad sorrow wistful gloomy grief dreary
magical magic enchanted fairy shimmer sparkle enchantment glimmer
"""
"""How it feels."""

TIMES = """
night midnight nocturnal nighttime nightfall
dawn sunrise daybreak morning
dusk evening twilight sunset
summer
winter wintry icy frosty
"""
"""When it is."""

QUALITIES = """
soft gentle light faint quiet low mild muffled serene subtle hushed silent still calm peaceful
loud heavy strong hard violent fierce wild high terrific tremendous furious torrential raging
distant far faraway remote afar
near nearby overhead
old ancient antique victorian georgian medieval
slow
fast rapid
small little tiny
large big great deep huge vast
dry
wet
child children boy girl kid
man woman men women
indoors inside interior indoor
"""
"""Shades of the same sound."""

UNAVAILABLE = """
silence stillness hush quietude nothing
voice speech speak talk conversation whisper shout scream cry sob shriek chant prayer yell word
foghorn
music piano violin organ melody tune orchestra song drum trumpet guitar harp flute waltz
"""
"""Sounds the library will not provide.

Voices belong to the cast and music to nobody's imagination but the reader's. They count
against a match, so that "voices whispering in Latin" finds nothing rather than something
silly.
"""

IGNORED = """
a an the of in on at to and or with from by for as is are was were be been its his her their
this that these those some any into over through against along across around under beneath
between beyond behind before after while during upon within without up down out off there here
it he she they sound noise ambience ambient atmosphere background effect audio scene tone bed
one two three four five six seven eight nine ten eleven twelve half hour next several few many
very quite rather somewhat slightly continuous constant occasional continually constantly
sometimes now then again outside outdoor outdoors something someone somebody only just all like
but not when where which who making make made come coming go going hear heard being each other
another more most almost echo echoing echoes once twice thrice noon midday
air steady steadily brisk briskly rhythmic hollow sharp sudden suddenly
"""
"""Words that say nothing about the sound."""

BROADER = {
    "hail": ("rain",),
    "nightingale": ("blackbird", "bird"),
    "blackbird": ("bird",),
    "skylark": ("bird",),
    "dove": ("bird",),
    "footstep": ("walk",),
    "gate": ("door",),
    "windchime": ("chime",),
    "sail": ("ship",),
}
"""A request for the first may be met with the second, not the other way round."""

OPPOSITES = (
    ("soft", "loud"),
    ("distant", "near"),
    ("slow", "fast"),
    ("small", "large"),
    ("dry", "wet"),
)

PHRASES = (
    (r"\bno sound\b|\bnot a (?:sound|whisper|breath)\b|\bcomplete quiet\b", " silence "),
    (r"\b(?:no|without|absence of|devoid of)\s+(?:any\s+|a\s+)?\w+(?:\s+or\s+\w+)?", " "),
    # Weather and water as figures of speech.
    (
        r"\b(?:storms?|thunder|showers?|hail|torrents?|floods?|waves?|seas?|rolls?|roars?|peals?"
        r"|bursts?|ripples?|cascades?) of (?:the )?(?=applause|clapping|laugh|hooves|hoofs|horses"
        r"|gun|cannon|bells?\b|faces|people|sparks|music|voices|emotion|feet|wheels|drums?)",
        " ",
    ),
    (r"\bthundering (?=hooves|hoofs|horses|applause|guns?|cannons?|feet)", " "),
    (r"\bcracks? of dawn\b", " dawn "),
    (r"\bbolts? of lightning\b", " lightning "),
    (r"\bwoods\b|\bin the wood\b", " forest "),
    (r"\b(?:cannon|artillery)[ -]?(?:fire|shots?)\b", " cannon "),
    (r"\b(?:gun|rifle|musket|pistol|small-arms)[ -]?fire\b", " gun "),
    (
        r"\bfir(?:e|es|ed|ing) (?=(?:of |a |an |the |his |her )*"
        r"(?:gun|shot|pistol|rifle|musket|cannon|revolver|artillery))",
        " ",
    ),
    (
        r"\b(gun|rifle|musket|pistol|cannon|revolver|artillery)s? (?:being )?fir(?:e|ed|ing)\b",
        r" \1 ",
    ),
    (r"\b(?:gun|rifle|pistol|musket|single)?[ -]?shots?\b", " gun "),
    (
        r"\bwhispers?(?:ing)? (?=(?:of |in )?(?:the )?(?:leaves|trees|wind|grass|pines|sea|waves))",
        " ",
    ),
    (r"\b(wind|leaves|trees|waves|sea) whisper\w*", r" \1 "),
    (
        r"\b(?:murmur\w*|babble|hum|buzz|low|distant|muffled) (?:of )?(?:many |distant |low )*"
        r"(?:voices?|conversations?|talk\w*|chatter\w*)\b(?! \w*(?:sing|chant|whisper|call|cry))",
        " crowd murmur ",
    ),
    (
        r"^(?!.*\b(?:stream|brook|river|water|fountain|sea|waves|wind|leaves|bees)\b)(.*)\bmurmur\w*",
        r"\1 crowd murmur ",
    ),
    (r"\bvoices murmur\w*|\bchatter\w*|\bpeople talking\b|\bhubbub\b", " crowd murmur "),
    (
        r"\b(?:crying|wailing) (?:baby|infant)\b|\b(?:baby|infant)(?:'s)? cr(?:y|ies|ying)\b",
        " baby ",
    ),
    (r"\bclap(?:ping)?s? of thunder\b", " thunder peal "),
    (r"\b(?:ship|steamer|car|motor|fog|train)(?:'?s)?[ -]?horns?\b", " foghorn "),
    (
        r"\b(?:bl(?:ow|ew)\w*|puff\w*|snuff\w*) (?:out )?(?:\w+ ){0,2}(?:candles?|lamps?)"
        r"|\b(?:candles?|lamps?) (?:being |is |was )?(?:blown|snuffed|puffed) out\b",
        " snuffed ",
    ),
    (r"\bwood[ -]?pigeons?\b", " pigeon "),
    (r"\b(?:hand )?clapp?ing\b", " applause "),
    (r"\bwind[ -]?chimes?\b", " windchime "),
    (r"\bgrandfather'?s? clocks?|\blong-?case clocks?", " old clock "),
    (r"\bcock[ -]crow\w*|\bcock-a-doodle\S*", " rooster crow "),
    (r"\btick[- ]?tock\w*", " tick "),
    (
        r"\bheart[ -]?beat\w*|\b(?:beating|pounding|thumping|racing) (?:of )?(?:\w+ )?heart\b"
        r"|\bheart (?:is |was )?(?:beat|pound|thump|rac)ing\b",
        " heartbeat ",
    ),
    (r"\bfoot[ -]?(?:steps?|falls?)\b|\bfeet\b|\bboots\b", " footstep "),
    (r"\bhorse-drawn\b", " horse "),
    (r"\bhorse'?s'? hoo\w+|\bhoof[ -]?beats?\b", " horse "),
    (
        r"\b(?:dressing|drawing|dining|sitting|living|morning|smoking|billiard)[ -]rooms?\b",
        " room ",
    ),
    (r"\btrees?\b", " forest "),
    (r"\bpines?\b|\boaks\b|\bfirs\b", " forest "),
    (r"\btypewriter keys?\b", " typewriter "),
    (r"\bturn(?:ing|ed|s)? (?:of |over )?(?:the |a )?pages?\b", " page turn "),
    (r"\bcity\b|\btown\b|\bvillage\b", " street "),
    (
        r"\bcrying (?=gull|seagull)|\bcr(?:y|ies) of (?:the |a )?(?=gull|seagull|owl|raven|crow)",
        " ",
    ),
)
"""Rewrites applied before words are looked at one by one, in this order."""
