"""A persistent, button-driven project board for a Discord channel.

Components v2 boards: a coloured Container with big headers, separators and one
card per project, each carrying its own Take button. Paginated across messages
so we never blow past Discord's ~40-component-per-message limit.

Per board (keyed by `kind`) the state is a small JSON file, written atomically.
Anyone can Add / Take / Leave / Status / Priority / Edit; Lead and Delete are
admin-only. Ticked-done projects strike through and auto-delete after a TTL.
"""
import json
import os
import time
import uuid
import asyncio
import logging

import discord
from discord import ui

import config
import emoji as emoji_mod

log = logging.getLogger("board")


# status -> (emoji, label, sort weight)
STATUS = {
    'wip':  ('\U0001F528', 'In progress', 0),
    'open': ('\U0001F195', 'Up for grabs', 1),
    'done': ('✅', 'Done', 2),
}
# priority -> (badge emoji, label, sort weight)  ('' badge = shown as nothing)
PRIORITY = {
    'high':    ('\U0001F534', 'High priority', 0),
    'normal':  ('', 'Normal', 1),
    'standby': ('⏸️', 'Stand by', 2),
    'low':     ('\U0001F53D', 'Low priority', 3),
}


def _ttl_human():
    if config.DONE_TTL <= 0:
        return ""
    days = config.DONE_TTL / 86400
    if days >= 1:
        n = int(days)
        return "{} day{}".format(n, "" if n == 1 else "s")
    hours = int(config.DONE_TTL / 3600)
    return "{} hour{}".format(hours, "" if hours == 1 else "s")


# ---------------------------------------------------------------- state I/O ---
def cfg(kind):
    if kind in config.BOARDS:
        return config.BOARDS[kind]
    return next(iter(config.BOARDS.values()))


def load(kind):
    c = cfg(kind)
    try:
        with open(c['path'], encoding='utf-8') as f:
            d = json.load(f)
    except Exception:
        d = {}
    d.setdefault('channel_id', c.get('channel_id'))
    d.setdefault('message_ids', None)
    d.setdefault('projects', [])
    return d


def save(kind, d):
    c = cfg(kind)
    os.makedirs(os.path.dirname(c['path']), exist_ok=True)
    tmp = c['path'] + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=2)
    os.replace(tmp, c['path'])


def status_of(p):
    st = p.get('status')
    if st in STATUS:
        return st
    return 'wip' if (p.get('assignees') or p.get('lead')) else 'open'


def priority_of(p):
    pr = p.get('priority')
    return pr if pr in PRIORITY else 'normal'


def ordered(d):
    return sorted(d['projects'], key=lambda p: (STATUS[status_of(p)][2],
                                                PRIORITY[priority_of(p)][2]))


def _lead_str(p):
    lead = p.get('lead')
    if not lead:
        return ''
    uid = lead.get('id')
    return '<@{}>'.format(uid) if uid else (lead.get('name') or '')


def _names(p):
    return ', '.join(a.get('name', '?') for a in p.get('assignees', []))


def _mentions(p):
    out = []
    for a in p.get('assignees', []):
        uid = a.get('id')
        out.append('<@{}>'.format(uid) if uid else a.get('name', '?'))
    return ', '.join(out)


def purge(d):
    if config.DONE_TTL <= 0:
        return False
    now = time.time()
    before = len(d['projects'])
    d['projects'] = [p for p in d['projects']
                     if not (status_of(p) == 'done' and p.get('done_at')
                             and now - p['done_at'] >= config.DONE_TTL)]
    return len(d['projects']) != before


def add_project(d, name, cat='', loc='', link='', desc='', priority='normal',
                by=None, by_name=None):
    """Append a project and return it. Shared by the modal and the webhook."""
    em, clean = emoji_mod.split_prefix(name)
    project = {
        'id': uuid.uuid4().hex[:8],
        'name': clean,
        'emoji': em,                 # '' -> auto-derived at render time
        'cat': (cat or '').strip(),
        'loc': (loc or '').strip(),
        'link': (link or '').strip(),
        'desc': (desc or '').strip(),
        'status': 'open',
        'priority': priority if priority in PRIORITY else 'normal',
        'lead': None,
        'assignees': [],
        'done_at': None,
        'by': by,
        'by_name': by_name,
        'at': time.time(),
    }
    d['projects'].append(project)
    return project


# ---------------------------------------------------------------- rendering ---
def _card_text(p):
    """Markdown body of one project card (Components v2 TextDisplay)."""
    name = p.get('name') or '(no name)'
    st = status_of(p)
    badge = PRIORITY[priority_of(p)][0]
    em = emoji_mod.for_project(p)
    prefix = '{} {}'.format(em, badge + ' ' if badge else '')
    if st == 'done':
        if config.DONE_TTL > 0:
            left = config.DONE_TTL - (time.time() - (p.get('done_at') or time.time()))
            tail = ('gone in {}h'.format(max(1, int(left // 3600))) if left < 86400
                    else 'gone in {}d'.format(max(0, int(left // 86400))))
            head = '{}~~**{}**~~  _( {} )_'.format(prefix, name, tail)
        else:
            head = '{}~~**{}**~~'.format(prefix, name)
    else:
        head = '{}**{}**'.format(prefix, name)
    cat = (p.get('cat') or '').strip()
    if cat:
        head += '   `{}`'.format(cat[:40])
    lead = _lead_str(p)
    if lead:
        head += '  ·  \U0001F451 {}'.format(lead)
    lines = [head]
    meta = []
    ass = p.get('assignees') or []
    if ass:
        meta.append('\U0001F477 {}'.format(_mentions(p)))
    elif st == 'open':
        meta.append('_up for grabs_')
    loc = (p.get('loc') or '').strip()
    if loc:
        meta.append('\U0001F4CD {}'.format(loc))
    link = (p.get('link') or '').strip()
    if link.startswith('http'):
        meta.append('[→ link]({})'.format(link))
    if meta:
        lines.append(' · '.join(meta))
    desc = (p.get('desc') or '').strip()
    if desc:
        first = desc.splitlines()[0]
        if len(first) > 180:
            first = first[:179] + '…'
        lines.append('↳ _{}_'.format(first))
    return '\n'.join(lines)


def build_pages(kind, d):
    """Return a list of LayoutView, one per Discord message."""
    c = cfg(kind)
    ord_list = ordered(d)
    claimable = [p for p in ord_list if status_of(p) != 'done']
    done = [p for p in ord_list if status_of(p) == 'done']

    pages = []
    state = {'view': None, 'cont': None, 'cost': 0, 'group': None, 'first': True}

    def open_page():
        v = ui.LayoutView(timeout=None)
        cont = ui.Container(accent_colour=c['color'])
        state['view'], state['cont'], state['cost'], state['group'] = v, cont, 1, None
        if state['first']:
            legend = ('-# \U0001F534 High priority  ·  ⏸️ Stand by  ·  '
                      '\U0001F53D Low priority   |   \U0001F451 lead  ·  '
                      '\U0001F477 helpers  ·  \U0001F4CD location')
            cont.add_item(ui.TextDisplay(
                content='# {}\n{}\n\n{}'.format(c['title'], c['blurb'], legend)))
            state['cost'] += 1
            state['first'] = False

    def close_page():
        if state['cont'] is not None:
            state['view'].add_item(state['cont'])
            pages.append(state['view'])
            state['view'] = state['cont'] = None

    open_page()
    for p in claimable:
        g = status_of(p)
        need = (2 if g != state['group'] else 1) + 3
        if state['cost'] + need > config.PAGE_BUDGET:
            close_page()
            open_page()
            need = 2 + 3
        if g != state['group']:
            em, label, _ = STATUS[g]
            state['cont'].add_item(ui.Separator())
            state['cont'].add_item(ui.TextDisplay(content='## {}  {}'.format(em, label)))
            state['cost'] += 2
            state['group'] = g
        else:
            state['cont'].add_item(ui.Separator(visible=False, spacing=discord.SeparatorSpacing.large))
            state['cost'] += 1
        sec = ui.Section(accessory=TakeButton(kind, p['id']))
        sec.add_item(ui.TextDisplay(content=_card_text(p)))
        state['cont'].add_item(sec)
        state['cost'] += 3

    if done:
        block = '\n'.join(_card_text(p) for p in done)
        if len(block) > 3500:
            block = block[:3500] + '\n…'
        need = 1 + 1 + 1
        if state['cost'] + need > config.PAGE_BUDGET:
            close_page()
            open_page()
        state['cont'].add_item(ui.Separator())
        ttl = _ttl_human()
        header = '## ✅  Done' + (' _(auto-deleted after {})_'.format(ttl) if ttl else '')
        state['cont'].add_item(ui.TextDisplay(content=header))
        state['cont'].add_item(ui.TextDisplay(content=block))
        state['cost'] += 3

    if not claimable and not done:
        state['cont'].add_item(ui.TextDisplay(
            content='_Nothing here yet. Hit **Add** below and drop the first project._'))
        state['cost'] += 1

    # action rows on the last page (two rows: 7 buttons total)
    if state['cost'] + 11 > config.PAGE_BUDGET:
        close_page()
        open_page()
    state['cont'].add_item(ui.Separator())
    row1 = ui.ActionRow()
    for action in ('add', 'leave', 'status', 'priority'):
        row1.add_item(ActBtn(kind, action))
    state['cont'].add_item(row1)
    row2 = ui.ActionRow()
    for action in ('lead', 'edit', 'delete'):
        row2.add_item(ActBtn(kind, action))
    state['cont'].add_item(row2)
    close_page()
    return pages


async def refresh(client, kind):
    d = load(kind)
    if purge(d):
        save(kind, d)
    cid = d.get('channel_id')
    ch = client.get_channel(cid) if cid else None
    if ch is None:
        return
    try:
        pages = build_pages(kind, d)
    except Exception:
        log.exception('build pages failed for board %s', kind)
        return
    ids = d.get('message_ids')
    if ids is None:
        ids = [d['message_id']] if d.get('message_id') else []
    d.pop('message_id', None)
    none = discord.AllowedMentions.none()
    newids = []
    for i, view in enumerate(pages):
        mid = ids[i] if i < len(ids) else None
        msg = None
        if mid:
            try:
                msg = await ch.fetch_message(mid)
            except Exception:
                msg = None
        if msg is not None:
            try:
                await msg.edit(view=view, allowed_mentions=none)
            except Exception:
                try:
                    await msg.delete()
                except Exception:
                    pass
                msg = None
        if msg is None:
            try:
                msg = await ch.send(view=view, allowed_mentions=none)
            except Exception:
                log.exception('send failed for board %s', kind)
                continue
        newids.append(msg.id)
    for extra in ids[len(pages):]:
        try:
            m = await ch.fetch_message(extra)
            await m.delete()
        except Exception:
            pass
    d['message_ids'] = newids
    save(kind, d)


# ---- interactive pieces -------------------------------------------------
_LINK_PLACEHOLDER = 'https://discord.com/channels/{}/...'.format(config.GUILD_ID or 'guild')


class ProjectAddModal(discord.ui.Modal):
    def __init__(self, kind, proj=None):
        super().__init__(title='Edit project' if proj else 'New project')
        self._kind = kind
        self._pid = proj['id'] if proj else None
        _name_default = ''
        if proj:
            _e = (proj.get('emoji') or '').strip()   # only a MANUAL emoji is prefilled
            _name_default = ('{} {}'.format(_e, proj.get('name', '')).strip()
                             if _e else (proj.get('name') or ''))
        self.p_name = discord.ui.TextInput(
            label='Project (start with an emoji to pick one)', required=True, max_length=100,
            default=_name_default,
            placeholder='e.g. ❄️ Snow farm  ·  paste an emoji or :snowflake:  ·  blank = auto')
        self.p_cat = discord.ui.TextInput(
            label='Category / tag (optional)', required=False, max_length=40,
            default=(proj.get('cat', '') if proj else ''),
            placeholder='e.g. Storage, Art, Build...')
        self.p_loc = discord.ui.TextInput(
            label='Location (optional)', required=False, max_length=100,
            default=(proj.get('loc', '') if proj else ''),
            placeholder='e.g. spawn, or 1200 -340')
        self.p_link = discord.ui.TextInput(
            label='Channel / thread link (optional)', required=False, max_length=200,
            default=(proj.get('link', '') if proj else ''),
            placeholder=_LINK_PLACEHOLDER)
        self.p_desc = discord.ui.TextInput(
            label='Description (optional)', style=discord.TextStyle.paragraph,
            required=False, max_length=1000,
            default=(proj.get('desc', '') if proj else ''),
            placeholder='What needs doing, notes, references...')
        for it in (self.p_name, self.p_cat, self.p_loc, self.p_link, self.p_desc):
            self.add_item(it)

    async def on_submit(self, interaction):
        kind = self._kind
        d = load(kind)
        if self._pid:
            for p in d['projects']:
                if p['id'] == self._pid:
                    em, nm = emoji_mod.split_prefix(str(self.p_name.value))
                    p['name'] = nm
                    p['cat'] = str(self.p_cat.value or '').strip()
                    p['emoji'] = em
                    p['loc'] = str(self.p_loc.value or '').strip()
                    p['link'] = str(self.p_link.value or '').strip()
                    p['desc'] = str(self.p_desc.value or '').strip()
                    break
            msg = 'Edited ✅'
        else:
            add_project(d, str(self.p_name.value),
                        cat=str(self.p_cat.value or ''),
                        loc=str(self.p_loc.value or ''),
                        link=str(self.p_link.value or ''),
                        desc=str(self.p_desc.value or ''),
                        by=interaction.user.id,
                        by_name=interaction.user.display_name)
            msg = 'Added ✅'
        save(kind, d)
        await interaction.response.send_message(msg, ephemeral=True)
        await refresh(interaction.client, kind)


def add_member(kind, pid, user):
    """Put the user on a project (join as helper). Returns (message, changed)."""
    d = load(kind)
    p = next((x for x in d['projects'] if x['id'] == pid), None)
    if p is None:
        return ('That project is gone.', False)
    name = (p.get('name') or '?')[:80]
    ass = p.setdefault('assignees', [])
    if any(a.get('id') == user.id for a in ass):
        return ('You’re already on **{}**. Use \U0001F6AA Leave to drop it.'.format(name), False)
    ass.append({'id': user.id, 'name': user.display_name})
    if status_of(p) != 'done':
        p['status'] = 'wip'
    save(kind, d)
    return ('You’re on **{}**. Go build. \U0001F477'.format(name), True)


def remove_member(kind, pid, user):
    """Take the user off a project (drop it, without deleting it)."""
    d = load(kind)
    p = next((x for x in d['projects'] if x['id'] == pid), None)
    if p is None:
        return ('That project is gone.', False)
    name = (p.get('name') or '?')[:80]
    ass = p.get('assignees', [])
    if not any(a.get('id') == user.id for a in ass):
        return ('You’re not on **{}**.'.format(name), False)
    p['assignees'] = [a for a in ass if a.get('id') != user.id]
    if not p['assignees'] and status_of(p) != 'done':
        p['status'] = 'open'
    save(kind, d)
    return ('You left **{}**. \U0001F44B'.format(name), True)


class TakeButton(discord.ui.DynamicItem[discord.ui.Button],
                 template=r'tb:take:(?P<kind>[a-z0-9_]+):(?P<pid>[0-9a-f]+)'):
    def __init__(self, kind, pid):
        self.kind = kind
        self.pid = pid
        super().__init__(discord.ui.Button(
            label='Take', emoji='\U0001F64B', style=discord.ButtonStyle.primary,
            custom_id='tb:take:{}:{}'.format(kind, pid)))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match['kind'], match['pid'])

    async def callback(self, interaction):
        msg, ok = add_member(self.kind, self.pid, interaction.user)
        await interaction.response.send_message(msg, ephemeral=True)
        if ok:
            await refresh(interaction.client, self.kind)


class ActBtn(discord.ui.DynamicItem[discord.ui.Button],
             template=r'tb:act:(?P<kind>[a-z0-9_]+):(?P<action>[a-z]+)'):
    _SPEC = {
        'add': ('Add', '➕', discord.ButtonStyle.success),
        'leave': ('Leave', '\U0001F6AA', discord.ButtonStyle.secondary),
        'status': ('Status', '\U0001F504', discord.ButtonStyle.secondary),
        'priority': ('Priority', '\U0001F6A9', discord.ButtonStyle.secondary),
        'lead': ('Lead', '\U0001F451', discord.ButtonStyle.secondary),
        'edit': ('Edit', '✏️', discord.ButtonStyle.secondary),
        'delete': ('Delete', '\U0001F5D1️', discord.ButtonStyle.danger),
    }

    def __init__(self, kind, action):
        self.kind = kind
        self.action = action
        lab, emo, sty = self._SPEC[action]
        super().__init__(discord.ui.Button(
            label=lab, emoji=emo, style=sty,
            custom_id='tb:act:{}:{}'.format(kind, action)))

    @classmethod
    async def from_custom_id(cls, interaction, item, match):
        return cls(match['kind'], match['action'])

    async def callback(self, interaction):
        await handle(interaction, self.kind, self.action)


class _PickSelect(discord.ui.Select):
    def __init__(self, kind, action, projects):
        self._kind = kind
        self._action = action
        opts = []
        for p in projects[:25]:
            em = STATUS[status_of(p)][0]
            label = ('{} {}'.format(em, p.get('name') or '(no name)'))[:100]
            sub = _names(p) or (p.get('desc') or '').replace('\n', ' ').strip()
            opts.append(discord.SelectOption(label=label, value=p['id'],
                                             description=(sub[:100] or None)))
        if not opts:
            opts = [discord.SelectOption(label='(empty)', value='_none')]
        super().__init__(placeholder='Pick a project...', min_values=1,
                         max_values=1, options=opts)

    async def callback(self, interaction):
        kind = self._kind
        pid = self.values[0]
        d = load(kind)
        p = next((x for x in d['projects'] if x['id'] == pid), None)
        if p is None:
            await interaction.response.edit_message(content='That project is gone.', view=None)
            return
        if self._action == 'edit':
            await interaction.response.send_modal(ProjectAddModal(kind, p))
            return
        if self._action == 'delete':
            d['projects'] = [x for x in d['projects'] if x['id'] != pid]
            save(kind, d)
            await interaction.response.edit_message(content='Deleted \U0001F5D1️', view=None)
            await refresh(interaction.client, kind)
            return
        if self._action == 'status':
            await interaction.response.edit_message(
                content='Set status for **{}**:'.format((p.get('name') or '?')[:80]),
                view=_StatusView(kind, pid))
            return
        if self._action == 'priority':
            await interaction.response.edit_message(
                content='Set priority for **{}**:'.format((p.get('name') or '?')[:80]),
                view=_PriorityView(kind, pid))
            return
        if self._action == 'lead':
            await interaction.response.send_modal(
                LeadSearchModal(kind, pid, p.get('name') or '?'))
            return
        if self._action in ('take', 'leave'):
            fn = add_member if self._action == 'take' else remove_member
            msg, ok = fn(kind, pid, interaction.user)
            await interaction.response.edit_message(content=msg, view=None)
            if ok:
                await refresh(interaction.client, kind)


class _PickView(discord.ui.View):
    def __init__(self, kind, action, projects):
        super().__init__(timeout=120)
        self.add_item(_PickSelect(kind, action, projects))


class _StatusSelect(discord.ui.Select):
    def __init__(self, kind, pid):
        self._kind = kind
        self._pid = pid
        opts = [discord.SelectOption(label=STATUS[s][1], value=s, emoji=STATUS[s][0])
                for s in ('open', 'wip', 'done')]
        super().__init__(placeholder='Pick a status...', min_values=1,
                         max_values=1, options=opts)

    async def callback(self, interaction):
        kind = self._kind
        d = load(kind)
        p = next((x for x in d['projects'] if x['id'] == self._pid), None)
        if p is None:
            await interaction.response.edit_message(content='That project is gone.', view=None)
            return
        new = self.values[0]
        p['status'] = new
        p['done_at'] = time.time() if new == 'done' else None
        save(kind, d)
        ttl = _ttl_human()
        extra = ' (auto-deletes in {})'.format(ttl) if (new == 'done' and ttl) else ''
        await interaction.response.edit_message(
            content='Status → **{}**{} ✅'.format(STATUS[new][1], extra), view=None)
        await refresh(interaction.client, kind)


class _StatusView(discord.ui.View):
    def __init__(self, kind, pid):
        super().__init__(timeout=120)
        self.add_item(_StatusSelect(kind, pid))


class _PrioritySelect(discord.ui.Select):
    def __init__(self, kind, pid):
        self._kind = kind
        self._pid = pid
        opts = []
        for s in ('high', 'normal', 'standby', 'low'):
            badge, label, _ = PRIORITY[s]
            opts.append(discord.SelectOption(label=label, value=s, emoji=(badge or None)))
        super().__init__(placeholder='Pick a priority...', min_values=1,
                         max_values=1, options=opts)

    async def callback(self, interaction):
        kind = self._kind
        d = load(kind)
        p = next((x for x in d['projects'] if x['id'] == self._pid), None)
        if p is None:
            await interaction.response.edit_message(content='That project is gone.', view=None)
            return
        p['priority'] = self.values[0]
        save(kind, d)
        await interaction.response.edit_message(
            content='Priority → **{}** ✅'.format(PRIORITY[self.values[0]][1]), view=None)
        await refresh(interaction.client, kind)


class _PriorityView(discord.ui.View):
    def __init__(self, kind, pid):
        super().__init__(timeout=120)
        self.add_item(_PrioritySelect(kind, pid))


def _set_lead(kind, pid, member):
    d = load(kind)
    p = next((x for x in d['projects'] if x['id'] == pid), None)
    if p is None:
        return ('That project is gone.', False)
    p['lead'] = {'id': member.id, 'name': member.display_name}
    if status_of(p) != 'done':
        p['status'] = 'wip'
    save(kind, d)
    return ('Lead → \U0001F451 {} ✅'.format(member.mention), True)


def _clear_lead(kind, pid):
    d = load(kind)
    p = next((x for x in d['projects'] if x['id'] == pid), None)
    if p is None:
        return ('That project is gone.', False)
    p['lead'] = None
    save(kind, d)
    return ('Lead cleared ✅', True)


def _search_members(interaction, query):
    """Members who can SEE this channel and match the query. Returns up to 25."""
    ql = query.lower()
    ch = interaction.channel
    pool = getattr(ch, 'members', None)
    if not pool:
        pool = interaction.guild.members if interaction.guild else []
    out, seen = [], set()
    for m in pool:
        if getattr(m, 'bot', False) or m.id in seen:
            continue
        hay = '{} {} {}'.format(m.display_name or '', getattr(m, 'name', '') or '',
                                getattr(m, 'global_name', '') or '').lower()
        if ql in hay:
            seen.add(m.id)
            out.append(m)
    return out[:25]


class LeadSearchModal(discord.ui.Modal):
    def __init__(self, kind, pid, pname):
        super().__init__(title='Set lead: {}'.format((pname or '?')[:38]))
        self._kind = kind
        self._pid = pid
        self.q = discord.ui.TextInput(
            label='Member name (or "none" to clear)', required=True, max_length=60,
            placeholder='Type part of their name...')
        self.add_item(self.q)

    async def on_submit(self, interaction):
        kind, pid = self._kind, self._pid
        q = str(self.q.value).strip()
        if q.lower() in ('none', 'clear', '-'):
            msg, ok = _clear_lead(kind, pid)
            await interaction.response.send_message(msg, ephemeral=True)
            if ok:
                await refresh(interaction.client, kind)
            return
        members = _search_members(interaction, q)
        if not members:
            await interaction.response.send_message(
                'No one with access to this channel matches “{}”. '
                'Try fewer letters. (The Lead feature needs the Server Members '
                'intent enabled.)'.format(q[:40]), ephemeral=True)
            return
        if len(members) == 1:
            msg, ok = _set_lead(kind, pid, members[0])
            await interaction.response.send_message(msg, ephemeral=True)
            if ok:
                await refresh(interaction.client, kind)
            return
        await interaction.response.send_message(
            'A few matches, pick the lead:',
            view=_LeadResultView(kind, pid, members), ephemeral=True)


class _LeadResultSelect(discord.ui.Select):
    def __init__(self, kind, pid, members):
        self._kind = kind
        self._pid = pid
        self._map = {str(m.id): m for m in members}
        opts = [discord.SelectOption(label=(m.display_name or m.name)[:100],
                                     value=str(m.id),
                                     description=('@' + m.name)[:100])
                for m in members]
        super().__init__(placeholder='Pick the lead...', min_values=1,
                         max_values=1, options=opts)

    async def callback(self, interaction):
        m = self._map.get(self.values[0])
        if m is None:
            await interaction.response.edit_message(content='That member is gone.', view=None)
            return
        msg, ok = _set_lead(self._kind, self._pid, m)
        await interaction.response.edit_message(content=msg, view=None)
        if ok:
            await refresh(interaction.client, self._kind)


class _LeadResultView(discord.ui.View):
    def __init__(self, kind, pid, members):
        super().__init__(timeout=120)
        self.add_item(_LeadResultSelect(kind, pid, members))


def _is_admin(user):
    perms = getattr(user, 'guild_permissions', None)
    return bool(perms and perms.administrator)


async def handle(interaction, kind, action):
    if action == 'add':
        await interaction.response.send_modal(ProjectAddModal(kind))
        return
    if action in ('lead', 'delete') and not _is_admin(interaction.user):
        what = 'set the project lead \U0001F451' if action == 'lead' else 'delete projects \U0001F5D1️'
        await interaction.response.send_message(
            'Only admins can {}.'.format(what), ephemeral=True)
        return
    if action == 'leave':
        d = load(kind)
        mine = [p for p in ordered(d)
                if any(a.get('id') == interaction.user.id for a in p.get('assignees', []))]
        if not mine:
            await interaction.response.send_message(
                'You’re not on any project here. \U0001F44B', ephemeral=True)
            return
        await interaction.response.send_message(
            'Which one to leave?', view=_PickView(kind, 'leave', mine), ephemeral=True)
        return
    d = load(kind)
    if not d['projects']:
        await interaction.response.send_message('No projects yet. Hit **Add**.', ephemeral=True)
        return
    prompts = {
        'take': 'Which project? (pick again to drop it)',
        'status': 'Which project to update?',
        'priority': 'Which project to prioritise?',
        'lead': 'Which project to set the lead for?',
        'edit': 'Which project to edit?',
        'delete': 'Which project to delete?',
    }
    await interaction.response.send_message(
        prompts.get(action, 'Pick one:'),
        view=_PickView(kind, action, ordered(d)), ephemeral=True)


async def post_here(interaction, kind):
    if not _is_admin(interaction.user):
        await interaction.response.send_message('Admins only.', ephemeral=True)
        return
    d = load(kind)
    d['channel_id'] = interaction.channel_id
    d['message_ids'] = None
    d.pop('message_id', None)
    save(kind, d)
    reindex()
    await interaction.response.send_message(
        'Posting the {} board here...'.format(cfg(kind)['title']), ephemeral=True)
    await refresh(interaction.client, kind)


def mine_text(uid):
    """List every project the user is assigned to (or leads), across all boards."""
    blocks = []
    for kind in config.BOARDS:
        d = load(kind)
        mine = []
        for p in ordered(d):
            is_lead = (p.get('lead') or {}).get('id') == uid
            is_help = any(a.get('id') == uid for a in p.get('assignees', []))
            if is_lead or is_help:
                mine.append((p, is_lead))
        if not mine:
            continue
        lines = ['**{}**'.format(cfg(kind)['title'])]
        for p, is_lead in mine:
            em = STATUS[status_of(p)][0]
            role = ' \U0001F451' if is_lead else ''
            extra = ''
            loc = (p.get('loc') or '').strip()
            if loc:
                extra = '  ·  \U0001F4CD {}'.format(loc)
            lines.append('{} {}{}{}'.format(em, p.get('name') or '(no name)', role, extra))
        blocks.append('\n'.join(lines))
    if not blocks:
        return ('You’re not on any project yet. Open a board and hit '
                '\U0001F64B **Take** on something. \U0001F44B')
    return '\n\n'.join(blocks)


# ---- channel index + optional stray-message guard -----------------------
_CHANNELS = {}


def reindex():
    _CHANNELS.clear()
    for kind in config.BOARDS:
        cid = load(kind).get('channel_id')
        if cid:
            _CHANNELS[cid] = kind


def channel_kind(cid):
    return _CHANNELS.get(cid)


async def guard(client, message):
    """Delete stray human messages in a board channel. Only if GUARD_ENABLED."""
    if not config.GUARD_ENABLED:
        return False
    kind = channel_kind(message.channel.id)
    if kind is None:
        return False
    try:
        await message.delete()
    except Exception:
        pass
    c = cfg(kind)
    tip = ('{} heads up, this channel is the **{}** board, not a chat.\n'
           'Use the buttons on the board, or type **/add** to post a project, '
           '**/take** to claim one and **/mine** to see yours.').format(
        message.author.mention, c['title'].strip())
    try:
        await message.channel.send(
            tip, delete_after=15,
            allowed_mentions=discord.AllowedMentions(users=True))
    except Exception:
        pass
    return True


async def cleanup_loop(client):
    while True:
        try:
            await asyncio.sleep(3600)
            for kind in config.BOARDS:
                d = load(kind)
                if purge(d):
                    save(kind, d)
                    await refresh(client, kind)
        except asyncio.CancelledError:
            break
        except Exception:
            log.exception('cleanup loop error')
