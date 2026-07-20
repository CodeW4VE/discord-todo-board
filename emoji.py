"""Auto-emoji for project cards.

Every card gets a themed emoji so the board reads at a glance instead of being a
wall of text. If the user types an emoji (or a :shortcode:) at the start of the
project name we use that; otherwise we derive one from keywords in the name /
category, falling back to a stable per-id pick.

These tables are just defaults, edit them freely for your own community. They
lean Minecraft-y because that's where this was born, but nothing breaks if a
keyword never matches: you simply get a fallback emoji.
"""

# Specific (material / mob / theme) keywords win over generic ones.
SPECIFIC = {
    'blaze': '\U0001F525', 'guardian': '\U0001F421', 'copper': '\U0001F7E0',
    'ice': '\U0001F9CA', 'slime': '\U0001F7E9', 'creeper': '\U0001F9E8',
    'gold': '\U0001FA99', 'iron': '⚙️', 'sugar': '\U0001F38B', 'cane': '\U0001F38B',
    'flower': '\U0001F338', 'sculk': '\U0001F7E6', 'shulker': '\U0001F7EA',
    'spawn': '\U0001F3D9️', 'piston': '⚡', 'bolt': '⚡', 'museum': '\U0001F3DB️',
    'potion': '⚗️', 'wither': '\U0001F480', 'ender': '\U0001F300',
    'pearl': '\U0001F52E', 'raid': '⚔️', 'barter': '\U0001F4B0', 'trade': '\U0001F4B0',
    'villager': '\U0001F9D1', 'tnt': '\U0001F9E8', 'wool': '\U0001F411', 'sheep': '\U0001F411',
    'bamboo': '\U0001F38D', 'kelp': '\U0001F33F', 'oak': '\U0001F333', 'wood': '\U0001FAB5',
    'stone': '\U0001FAA8', 'cobble': '\U0001FAA8', 'dirt': '\U0001F7EB', 'sand': '\U0001F3D6️',
    'concrete': '\U0001F9F1', 'glass': '\U0001FA9F', 'furnace': '\U0001F525',
    'honey': '\U0001F36F', 'bee': '\U0001F41D', 'amethyst': '\U0001F49C',
    'geode': '\U0001F48E', 'crystal': '\U0001F48E', 'sponge': '\U0001F9FD',
    'nether': '\U0001F525', 'quartz': '⬜', 'xp': '✨', 'exp': '✨',
    'mob': '\U0001F47E', 'cannon': '\U0001F3AF', 'snow': '❄️',
}

# :shortcode: -> emoji, for the common ones (Discord doesn't expand these inside
# modal inputs, so we do it ourselves).
SHORTCODES = {
    'snowflake': '❄️', 'snow': '❄️', 'fire': '\U0001F525', 'flame': '\U0001F525',
    'droplet': '\U0001F4A7', 'ice': '\U0001F9CA', 'star': '⭐', 'star2': '\U0001F31F',
    'gem': '\U0001F48E', 'diamond': '\U0001F48E', 'hammer': '\U0001F528', 'pick': '⛏️',
    'seedling': '\U0001F331', 'herb': '\U0001F33F', 'deciduous_tree': '\U0001F333',
    'evergreen_tree': '\U0001F332', 'palm_tree': '\U0001F334', 'sparkles': '✨',
    'zap': '⚡', 'package': '\U0001F4E6', 'bricks': '\U0001F9F1', 'gear': '⚙️',
    'wrench': '\U0001F527', 'shield': '\U0001F6E1️', 'crossed_swords': '⚔️',
    'skull': '\U0001F480', 'ghost': '\U0001F47E', 'honey_pot': '\U0001F36F',
    'bee': '\U0001F41D', 'fish': '\U0001F41F', 'sheep': '\U0001F411', 'ocean': '\U0001F30A',
    'sunny': '☀️', 'crown': '\U0001F451', 'art': '\U0001F3A8', 'house': '\U0001F3E0',
    'city': '\U0001F3D9️', 'dart': '\U0001F3AF', 'game_die': '\U0001F3B2',
    'test_tube': '\U0001F9EA', 'alembic': '⚗️', 'crystal_ball': '\U0001F52E',
    'coin': '\U0001FA99', 'moneybag': '\U0001F4B0', 'boom': '\U0001F4A5',
    'rock': '\U0001FAA8', 'wood': '\U0001FAB5', 'cherry_blossom': '\U0001F338',
    'sunflower': '\U0001F33B', 'tulip': '\U0001F337', 'rose': '\U0001F339',
    'cactus': '\U0001F335', 'bamboo': '\U0001F38D', 'sunny_side': '☀️',
}

# Broader themes that only apply when nothing more specific matched.
GENERIC = {
    'storage': '\U0001F4E6', 'sort': '\U0001F4E6', 'crafter': '\U0001F6E0️',
    'craft': '\U0001F6E0️', 'auto': '⚙️', 'perimeter': '\U0001F9F1',
    'dig': '⛏️', 'deco': '\U0001F3A8', 'farm': '\U0001F33E', 'hub': '\U0001F578️',
    'module': '\U0001F9E9', 'build': '\U0001F3D7️', 'design': '\U0001F3A8',
}

FALLBACK = ['\U0001F4E6', '⚙️', '\U0001F527', '\U0001F3D7️', '\U0001F9ED',
            '\U0001F5C2️', '\U0001F4CC', '\U0001F528', '\U0001FA9F', '\U0001F3B2',
            '\U0001F9E9', '\U0001F6A7', '\U0001F4CB', '\U0001F5FA️']


def derive(name, cat='', seed=''):
    text = '{} {}'.format(name or '', cat or '').lower()
    for table in (SPECIFIC, GENERIC):
        for kw in sorted(table, key=len, reverse=True):
            if kw in text:
                return table[kw]
    key = (seed or name or '?')
    return FALLBACK[sum(ord(c) for c in key) % len(FALLBACK)]


def for_project(p):
    e = (p.get('emoji') or '').strip()
    return e if e else derive(p.get('name', ''), p.get('cat', ''), p.get('id', ''))


def _is_emoji_cp(cp):
    return (0x1F000 <= cp <= 0x1FAFF or 0x2600 <= cp <= 0x27BF
            or 0x2B00 <= cp <= 0x2BFF or 0x2300 <= cp <= 0x23FF
            or 0x2190 <= cp <= 0x21FF or cp in (0x24C2, 0x203C, 0x2049, 0x2122, 0x2139))


def split_prefix(text):
    """If the text starts with emoji(s) or a :shortcode:, take the first emoji
    and strip the whole leading emoji+space run off the name.
    Returns (emoji, clean_name). Keeps a name from ever holding a stray emoji.
    """
    text = (text or '').strip()
    if not text:
        return ('', text)
    if text[0] == ':':
        end = text.find(':', 1)
        if end > 1:
            code = text[1:end].lower()
            rest = text[end + 1:].strip()
            if code in SHORTCODES and rest:
                return (SHORTCODES[code], rest)
    if not _is_emoji_cp(ord(text[0])):
        return ('', text)
    i, n = 0, len(text)
    while i < n:
        cp = ord(text[i])
        if (_is_emoji_cp(cp) or cp in (0x200D, 0xFE0F)
                or 0x1F3FB <= cp <= 0x1F3FF or text[i] == ' '):
            i += 1
        else:
            break
    run, rest = text[:i], text[i:].strip()
    if not rest:                       # only emojis typed: keep as-is, use auto
        return ('', text)
    chosen = (run.split(' ')[0].strip() or run.strip())   # first emoji token
    return (chosen, rest)
