"""Offline smoke test: config load + state + page building, no Discord login."""
import os
import asyncio
import tempfile

os.environ["DISCORD_TOKEN"] = "x.y.z"          # not used, just to pass config
os.environ["BOARD_CHANNEL_ID"] = "123456789012345678"
os.environ["BOARD_TITLE"] = "Test Board"
os.environ["DATA_DIR"] = tempfile.mkdtemp()

import config
import board
import webhook


def main():
    assert list(config.BOARDS) == ["board"], config.BOARDS
    kind = "board"

    d = board.load(kind)
    board.add_project(d, "❄️ Snow farm", cat="Farm", loc="spawn",
                      desc="north wall", by=1, by_name="tester", priority="high")
    board.add_project(d, "Copper factory", cat="Storage", by=2, by_name="t2")
    board.add_project(d, ":gem: Amethyst thing", by=3, by_name="t3")
    board.save(kind, d)

    # reload from disk, tweak states
    d = board.load(kind)
    assert len(d["projects"]) == 3
    p0, p1, p2 = d["projects"]
    assert p0["name"] == "Snow farm" and p0["emoji"] == "❄️", p0
    assert p2["emoji"], p2  # :gem: shortcode -> emoji
    # simulate a Take on p1 -> should flip to wip
    msg, ok = board.add_member(kind, p1["id"], type("U", (), {"id": 99, "display_name": "Neo"})())
    assert ok, msg
    # mark p0 done
    d = board.load(kind)
    d["projects"][0]["status"] = "done"
    d["projects"][0]["done_at"] = 0  # ancient -> should be purged if TTL>0
    board.save(kind, d)

    # rendering must not blow up (LayoutView needs a running loop)
    async def render():
        d = board.load(kind)
        board.purge(d)
        pages = board.build_pages(kind, d)
        assert len(pages) >= 1, "no pages built"
        # each page must be a LayoutView
        import discord
        for pg in pages:
            assert isinstance(pg, discord.ui.LayoutView)
        return pages

    pages = asyncio.run(render())
    print("pages built:", len(pages))

    # webhook app builds
    class FakeClient:
        loop = asyncio.new_event_loop()
    app = webhook.build_app(FakeClient())
    assert app is not None

    # mine_text
    txt = board.mine_text(99)
    assert "Test Board" in txt, txt

    # card text for the done one
    d = board.load(kind)
    print("OK: everything rendered.")


if __name__ == "__main__":
    main()
