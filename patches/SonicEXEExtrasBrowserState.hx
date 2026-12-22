package states;

import haxe.Json;
import flixel.FlxG;
import flixel.FlxSprite;
import flixel.text.FlxText;
import flixel.text.FlxText.FlxTextBorderStyle;
import flixel.util.FlxColor;

#if web
import cutscenes.WebVideoCutscene;
#end

class SonicEXEExtrasBrowserState extends MusicBeatState
{
    var category:String;
    var screenTitle:String;
    var entries:Array<Dynamic> = [];
    var selected:Int = 0;
    var listLabels:Array<FlxText> = [];
    var selectedTitle:FlxText;
    var detailText:FlxText;
    var statusText:FlxText;

    public function new(category:String, screenTitle:String)
    {
        super();
        this.category = category;
        this.screenTitle = screenTitle;
    }

    override function create():Void
    {
        super.create();
        FlxG.mouse.visible = false;

        var bg:FlxSprite = new FlxSprite().loadGraphic(Paths.image("sonicexe-options/bg"));
        bg.setGraphicSize(FlxG.width, FlxG.height);
        bg.updateHitbox();
        bg.scrollFactor.set();
        bg.color = 0xFF9B1725;
        add(bg);

        var shade:FlxSprite = new FlxSprite().makeGraphic(FlxG.width, FlxG.height, 0xA9000000);
        shade.scrollFactor.set();
        add(shade);

        var heading:FlxText = new FlxText(0, 22, FlxG.width, screenTitle, 32);
        heading.setFormat(Paths.font("sonichud.ttf"), 32, FlxColor.WHITE, CENTER,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        heading.scrollFactor.set();
        add(heading);

        var raw:String = Paths.getTextFromFile("data/sonicexe-extras-" + category + ".json");
        if (raw != null && raw.length > 0)
        {
            try
            {
                var payload:Dynamic = Json.parse(raw);
                var parsed:Dynamic = Reflect.field(payload, "entries");
                if (parsed != null) entries = cast parsed;
            }
            catch (error:Dynamic)
            {
                trace("Extras catalogue failed to parse (" + category + "): " + error);
            }
        }

        var divider:FlxSprite = new FlxSprite(FlxG.width * 0.43, 90)
            .makeGraphic(3, FlxG.height - 160, 0x99FFFFFF);
        divider.scrollFactor.set();
        add(divider);

        for (i in 0...9)
        {
            var label:FlxText = new FlxText(35, 112 + i * 54, FlxG.width * 0.37, "", 18);
            label.setFormat(Paths.font("sonichud.ttf"), 18, FlxColor.WHITE, LEFT,
                FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
            label.scrollFactor.set();
            listLabels.push(label);
            add(label);
        }

        selectedTitle = new FlxText(FlxG.width * 0.47, 120, FlxG.width * 0.48, "", 26);
        selectedTitle.setFormat(Paths.font("sonichud.ttf"), 26, 0xFFFFE0E4, LEFT,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        selectedTitle.scrollFactor.set();
        add(selectedTitle);

        detailText = new FlxText(FlxG.width * 0.47, 178, FlxG.width * 0.48, "", 18);
        detailText.setFormat(Paths.font("sonichud.ttf"), 18, FlxColor.WHITE, LEFT,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        detailText.scrollFactor.set();
        add(detailText);

        statusText = new FlxText(FlxG.width * 0.47, FlxG.height - 118, FlxG.width * 0.48, "", 16);
        statusText.setFormat(Paths.font("sonichud.ttf"), 16, 0xFFFFC4CC, LEFT,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        statusText.scrollFactor.set();
        add(statusText);

        var help:FlxText = new FlxText(0, FlxG.height - 40, FlxG.width,
            "UP / DOWN: SELECT     ENTER: ACTION     ESC: BACK", 15);
        help.setFormat(Paths.font("sonichud.ttf"), 15, 0xFFFFC4CC, CENTER,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        help.scrollFactor.set();
        add(help);

        if (entries.length > 0)
            refreshSelection();
        else
        {
            selectedTitle.text = "NO ENTRIES AVAILABLE";
            detailText.text = "The original catalogue was not included in this browser build.";
            statusText.text = "";
        }
    }

    function field(entry:Dynamic, name:String, fallback:String = ""):String
    {
        if (entry == null) return fallback;
        var value:Dynamic = Reflect.field(entry, name);
        return value == null ? fallback : Std.string(value);
    }

    function refreshSelection():Void
    {
        var first:Int = Std.int(Math.max(0, Math.min(selected - 4, entries.length - listLabels.length)));
        for (i in 0...listLabels.length)
        {
            var index:Int = first + i;
            if (index >= entries.length)
            {
                listLabels[i].visible = false;
                continue;
            }

            listLabels[i].visible = true;
            listLabels[i].text = field(entries[index], "name", "Untitled");
            listLabels[i].color = index == selected ? FlxColor.WHITE : 0xFFB7A9AB;
            listLabels[i].alpha = index == selected ? 1.0 : 0.72;
        }

        var entry:Dynamic = entries[selected];
        selectedTitle.text = field(entry, "name", "Untitled");
        detailText.text = "";
        statusText.text = "";

        switch (category)
        {
            case "bios":
                var artist:String = field(entry, "artist", "");
                detailText.text = field(entry, "description", "Official character reference entry.");
                if (artist.length > 0) detailText.text += "\n\nARTIST: " + artist;
                statusText.text = "CHARACTER REFERENCE";
            case "dagarden":
                detailText.text = "Original D.A. Garden soundtrack entry.\n\nSelect this track and press ENTER to preview it.";
                statusText.text = "TRACK: " + field(entry, "song", "");
            case "cutscenes":
                detailText.text = "Original EXEUNOFFICIAL cutscene.";
                statusText.text = "ENTER: PLAY CUTSCENE";
            case "achievements":
                detailText.text = field(entry, "description", "");
                statusText.text = field(entry, "secret", "false") == "true"
                    ? "SECRET ACHIEVEMENT — LOCKED"
                    : "ACHIEVEMENT — LOCKED";
            case "credits":
                var section:String = field(entry, "section", "");
                detailText.text = field(entry, "role", "");
                statusText.text = section;
        }
    }

    function activateEntry():Void
    {
        if (entries.length == 0 || selected < 0 || selected >= entries.length) return;
        var entry:Dynamic = entries[selected];

        switch (category)
        {
            case "dagarden":
                var song:String = field(entry, "song", "");
                if (song.length > 0)
                {
                    FlxG.sound.playMusic(Paths.inst(song), 0.82, false);
                    statusText.text = "NOW PLAYING: " + field(entry, "name", song);
                }
            case "cutscenes":
                var clip:String = field(entry, "path", "");
                if (clip.length > 0)
                {
                    FlxG.sound.music.stop();
                    #if web
                    WebVideoCutscene.start(clip, function():Void {});
                    #else
                    statusText.text = "CUTSCENE PLAYBACK IS AVAILABLE IN THE BROWSER BUILD.";
                    #end
                }
            default:
                // Character Bios, Achievements, and Credits are browsed as entries.
        }
    }

    function changeSelection(change:Int):Void
    {
        if (entries.length == 0) return;
        selected = (selected + change + entries.length) % entries.length;
        FlxG.sound.play(Paths.sound("scrollMenu"));
        refreshSelection();
    }

    override function update(elapsed:Float):Void
    {
        super.update(elapsed);
        if (controls.UI_UP_P) changeSelection(-1);
        if (controls.UI_DOWN_P) changeSelection(1);
        if (controls.ACCEPT) activateEntry();
        if (controls.BACK)
        {
            FlxG.sound.music.stop();
            MusicBeatState.switchState(new SonicEXEExtrasState());
        }
    }
}
