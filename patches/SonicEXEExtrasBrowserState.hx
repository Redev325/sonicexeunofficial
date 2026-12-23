package states;

import haxe.Json;
import flixel.FlxG;
import flixel.FlxSprite;
import flixel.text.FlxText;
import flixel.text.FlxText.FlxTextBorderStyle;
import flixel.util.FlxColor;

import backend.Highscore;
#if ACHIEVEMENTS_ALLOWED
import backend.Achievements;
#end
#if web
import cutscenes.WebVideoCutscene;
#end

class SonicEXEExtrasBrowserState extends MusicBeatState
{
    var category:String;
    var screenTitle:String;
    var entries:Array<Dynamic> = [];
    var selected:Int = 0;
    var selectedVariant:Int = 0;

    var listLabels:Array<FlxText> = [];
    var listBoxes:Array<FlxSprite> = [];
    var selector:FlxSprite;
    var selectedTitle:FlxText;
    var detailText:FlxText;
    var statusText:FlxText;
    var previewSprite:FlxSprite;
    var flagSprite:FlxSprite;
    var pageLogo:FlxSprite;
    var activePreviewSong:String = "";
    var previewLoadToken:Int = 0;
    var previewLoading:Bool = false;

    public function new(category:String, screenTitle:String)
    {
        super();
        this.category = category;
        this.screenTitle = screenTitle;
    }

    override function create():Void
    {
        super.create();
        FlxG.mouse.visible = true;

        buildBackground();
        loadCatalogue();

        var dim:FlxSprite = new FlxSprite().makeGraphic(FlxG.width, FlxG.height, 0x77000000);
        dim.scrollFactor.set();
        add(dim);

        addPageArtwork();

        var heading:FlxText = new FlxText(0, 24, FlxG.width, screenTitle, 30);
        heading.setFormat(Paths.font("sonichud.ttf"), 30, FlxColor.WHITE, CENTER,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        heading.scrollFactor.set();
        add(heading);

        var leftPanel:FlxSprite = new FlxSprite(18, 102)
            .loadGraphic(Paths.image("sonicexe-extras/hub/boxextras"));
        leftPanel.setGraphicSize(315, FlxG.height - 160);
        leftPanel.updateHitbox();
        leftPanel.alpha = 0.72;
        leftPanel.scrollFactor.set();
        add(leftPanel);

        var divider:FlxSprite = new FlxSprite(345, 100)
            .makeGraphic(3, FlxG.height - 155, 0x99FFFFFF);
        divider.scrollFactor.set();
        add(divider);

        for (i in 0...9)
        {
            var y = 116 + i * 57;
            var box:FlxSprite = new FlxSprite(28, y)
                .loadGraphic(Paths.image("sonicexe-extras/hub/boxextras"));
            box.setGraphicSize(294, 45);
            box.updateHitbox();
            box.alpha = 0.58;
            box.scrollFactor.set();
            listBoxes.push(box);
            add(box);

            var label:FlxText = new FlxText(42, y + 9, 270, "", 17);
            label.setFormat(Paths.font("sonichud.ttf"), 17, FlxColor.WHITE, LEFT,
                FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
            label.scrollFactor.set();
            listLabels.push(label);
            add(label);
        }

        selector = new FlxSprite().loadGraphic(Paths.image("sonicexe-extras/hub/select"));
        selector.setGraphicSize(304, 49);
        selector.updateHitbox();
        selector.scrollFactor.set();
        add(selector);

        previewSprite = new FlxSprite(385, 150);
        previewSprite.scrollFactor.set();
        add(previewSprite);

        flagSprite = new FlxSprite(690, 152);
        flagSprite.scrollFactor.set();
        add(flagSprite);

        selectedTitle = new FlxText(750, 130, FlxG.width - 780, "", 26);
        selectedTitle.setFormat(Paths.font("sonichud.ttf"), 26, 0xFFFFE0E4, LEFT,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        selectedTitle.scrollFactor.set();
        add(selectedTitle);

        detailText = new FlxText(750, 182, FlxG.width - 780, "", 16);
        detailText.setFormat(Paths.font("sonichud.ttf"), 16, FlxColor.WHITE, LEFT,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        detailText.lineSpacing = 2;
        detailText.scrollFactor.set();
        add(detailText);

        statusText = new FlxText(375, FlxG.height - 100, FlxG.width - 405, "", 16);
        statusText.setFormat(Paths.font("sonichud.ttf"), 16, 0xFFFFC4CC, LEFT,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        statusText.scrollFactor.set();
        add(statusText);

        var help:FlxText = new FlxText(0, FlxG.height - 36, FlxG.width,
            "UP / DOWN: SELECT     LEFT / RIGHT: VARIANT     ENTER: ACTION     ESC: BACK", 14);
        help.setFormat(Paths.font("sonichud.ttf"), 14, 0xFFFFC4CC, CENTER,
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

    function buildBackground():Void
    {
        var bg:FlxSprite;
        switch (category)
        {
            case "bios":
                bg = new FlxSprite().loadGraphic(Paths.image("sonicexe-extras/bios/backdrop"));
                bg.setGraphicSize(FlxG.width, FlxG.height);
                bg.updateHitbox();
                bg.color = 0xFFB90030;
            case "dagarden":
                bg = new FlxSprite().makeGraphic(FlxG.width, FlxG.height, 0xFF5A0712);
            case "cutscenes":
                bg = new FlxSprite().loadGraphic(Paths.image("sonicexe-extras/cutscenes/cutscene"));
                bg.setGraphicSize(FlxG.width, FlxG.height);
                bg.updateHitbox();
            default:
                bg = new FlxSprite().loadGraphic(Paths.image("sonicexe-extras/hub/extras"));
                bg.setGraphicSize(FlxG.width, FlxG.height);
                bg.updateHitbox();
                bg.color = category == "credits" ? 0xFF8C1826 : 0xFFB52A32;
        }
        bg.scrollFactor.set();
        add(bg);
    }

    function addPageArtwork():Void
    {
        var path = "";
        switch (category)
        {
            case "bios": path = "sonicexe-extras/bios/characterbios";
            case "cutscenes": path = "sonicexe-extras/cutscenes/box";
            case "credits": path = "sonicexe-extras/credits/missing_icon";
        }

        if (category == "dagarden")
        {
            var marco:FlxSprite = new FlxSprite(0, 0)
                .loadGraphic(Paths.image("sonicexe-extras/dagarden/sprites/marcogris"));
            marco.scale.set(0.34, 0.34);
            marco.updateHitbox();
            marco.scrollFactor.set();
            add(marco);

            pageLogo = new FlxSprite(70, 35)
                .loadGraphic(Paths.image("sonicexe-extras/dagarden/sprites/dagarden"));
            pageLogo.scale.set(0.34, 0.34);
            pageLogo.updateHitbox();
            pageLogo.scrollFactor.set();
            add(pageLogo);
        }
        else if (path.length > 0)
        {
            pageLogo = new FlxSprite(34, 28).loadGraphic(Paths.image(path));
            pageLogo.setGraphicSize(Std.int(category == "bios" ? 280 : 250));
            pageLogo.updateHitbox();
            pageLogo.scrollFactor.set();
            add(pageLogo);
        }

        if (category == "credits")
        {
            var lava:FlxSprite = new FlxSprite(0, FlxG.height - 220);
            lava.frames = Paths.getSparrowAtlas("sonicexe-extras/credits/lava");
            lava.animation.addByPrefix("idle", "idle", 24, true);
            lava.animation.play("idle", true);
            lava.setGraphicSize(FlxG.width, 245);
            lava.updateHitbox();
            lava.alpha = 0.42;
            lava.scrollFactor.set();
            add(lava);

            var burst:FlxSprite = new FlxSprite(FlxG.width - 260, 80);
            burst.frames = Paths.getSparrowAtlas("sonicexe-extras/credits/explosion");
            burst.animation.addByPrefix("idle", "idle", 24, true);
            burst.animation.play("idle", true);
            burst.setGraphicSize(190, 190);
            burst.updateHitbox();
            burst.alpha = 0.48;
            burst.scrollFactor.set();
            add(burst);
        }

        if (category == "bios")
        {
            var circle:FlxSprite = new FlxSprite(690, 490)
                .loadGraphic(Paths.image("sonicexe-extras/bios/biosCircle"));
            circle.setGraphicSize(106, 106);
            circle.updateHitbox();
            circle.alpha = 0.9;
            circle.scrollFactor.set();
            add(circle);
        }
        else if (category == "dagarden")
        {
            var spikes:FlxSprite = new FlxSprite(0, FlxG.height - 145)
                .loadGraphic(Paths.image("sonicexe-extras/dagarden/sprites/spikes"));
            spikes.setGraphicSize(FlxG.width, 120);
            spikes.updateHitbox();
            spikes.alpha = 0.55;
            spikes.scrollFactor.set();
            add(spikes);
        }
        else if (category == "cutscenes")
        {
            var box:FlxSprite = new FlxSprite(380, 470)
                .loadGraphic(Paths.image("sonicexe-extras/cutscenes/box"));
            box.setGraphicSize(450, 100);
            box.updateHitbox();
            box.alpha = 0.55;
            box.scrollFactor.set();
            add(box);
        }
    }

    function loadCatalogue():Void
    {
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

        #if ACHIEVEMENTS_ALLOWED
        registerAchievements();
        syncDerivedAchievements();
        if (category == "credits") unlockAchievement("credits");
        #end
    }

    function field(entry:Dynamic, name:String, fallback:String = ""):String
    {
        if (entry == null) return fallback;
        var value:Dynamic = Reflect.field(entry, name);
        return value == null ? fallback : Std.string(value);
    }

    function boolField(entry:Dynamic, name:String, fallback:Bool = false):Bool
    {
        if (entry == null) return fallback;
        var value:Dynamic = Reflect.field(entry, name);
        if (value == null) return fallback;
        if (Std.isOfType(value, Bool)) return value;
        return Std.string(value).toLowerCase() == "true";
    }

    function refreshSelection():Void
    {
        if (entries.length == 0 || selected < 0 || selected >= entries.length) return;

        var first:Int = Std.int(Math.max(0, Math.min(selected - 4, entries.length - listLabels.length)));
        for (i in 0...listLabels.length)
        {
            var index:Int = first + i;
            if (index >= entries.length)
            {
                listLabels[i].visible = false;
                listBoxes[i].visible = false;
                continue;
            }

            listLabels[i].visible = true;
            listBoxes[i].visible = true;
            listLabels[i].text = field(entries[index], "name", "Untitled");
            listLabels[i].color = index == selected ? FlxColor.WHITE : 0xFFE1C4C8;
            listLabels[i].alpha = index == selected ? 1.0 : 0.72;
            listBoxes[i].alpha = index == selected ? 0.86 : 0.48;
        }

        var selectedRow:Int = selected - first;
        selector.visible = selectedRow >= 0 && selectedRow < listBoxes.length;
        if (selector.visible)
            selector.setPosition(listBoxes[selectedRow].x - 5, listBoxes[selectedRow].y - 2);

        var entry:Dynamic = entries[selected];
        var detail:Dynamic = entry;
        if (category == "bios")
        {
            var variants:Dynamic = Reflect.field(entry, "variants");
            if (variants != null)
            {
                var variantList:Array<Dynamic> = cast variants;
                if (variantList.length > 0)
                {
                    if (selectedVariant >= variantList.length) selectedVariant = 0;
                    detail = variantList[selectedVariant];
                }
            }
        }

        selectedTitle.text = field(detail, "name", field(entry, "name", "Untitled"));
        detailText.text = "";
        statusText.text = "";
        flagSprite.visible = false;
        previewSprite.visible = true;

        switch (category)
        {
            case "bios":
                var portrait = field(detail, "portrait", "");
                setPreview(portrait, "sonicexe-extras/bios/characterbios", 370, 145, 330, 395);
                var bio = field(detail, "bio", "No biography was supplied for this character.");
                var artist = field(detail, "artist", "");
                detailText.text = bio;
                if (artist.length > 0) detailText.text += "\n\nARTIST: " + artist;
                var variants:Dynamic = Reflect.field(entry, "variants");
                var variantCount = 1;
                if (variants != null)
                {
                    var variantListForCount:Array<Dynamic> = cast variants;
                    variantCount = variantListForCount.length;
                }
                statusText.text = "CHARACTER REFERENCE     VARIANT " + (selectedVariant + 1) + " / " + variantCount;
            case "dagarden":
                var cover = field(entry, "cover", "");
                setPreview(cover, "sonicexe-extras/dagarden/sprites/disk", 385, 160, 310, 310);
                detailText.text = "D.A. GARDEN ORIGINAL TRACK\n\nSelect this entry and press ENTER to preview its instrumental.";
                statusText.text = "TRACK: " + field(entry, "song", "");
                if (activePreviewSong == field(entry, "song", "") && FlxG.sound.music != null && FlxG.sound.music.playing)
                    statusText.text += "     NOW PLAYING";
                else if (previewLoading)
                    statusText.text += "     LOADING INSTRUMENTAL...";
            case "cutscenes":
                setPreview("sonicexe-extras/cutscenes/cutscene", "", 390, 160, 330, 285);
                detailText.text = "ORIGINAL EXEUNOFFICIAL CUTSCENE\n\nPress ENTER to play this scene. The video opens in the browser's native video layer.";
                statusText.text = "ENTER: PLAY CUTSCENE";
            case "achievements":
                #if ACHIEVEMENTS_ALLOWED
                var id = field(entry, "id", "");
                var unlocked = id.length > 0 && Achievements.isUnlocked(id);
                var iconPath = unlocked ? field(entry, "icon", "sonicexe-extras/achievements/locked")
                    : "sonicexe-extras/achievements/locked";
                setPreview(iconPath, "sonicexe-extras/achievements/locked", 405, 190, 190, 190);
                var secret = boolField(entry, "secret", false);
                selectedTitle.text = (!unlocked && secret) ? "???" : field(entry, "name", "Achievement");
                detailText.text = field(entry, "description", "");
                statusText.text = unlocked ? "ACHIEVEMENT UNLOCKED" : (secret ? "SECRET ACHIEVEMENT — LOCKED" : "ACHIEVEMENT — LOCKED");
                #else
                setPreview("sonicexe-extras/achievements/locked", "", 405, 190, 190, 190);
                detailText.text = field(entry, "description", "");
                statusText.text = "ACHIEVEMENT SAVE SUPPORT IS DISABLED IN THIS BUILD.";
                #end
            case "credits":
                var iconPath = field(entry, "icon", "");
                if (iconPath.length == 0) iconPath = "sonicexe-extras/credits/missing_icon";
                setPreview(iconPath, "sonicexe-extras/credits/missing_icon", 390, 155, 175, 175);
                var nation = field(entry, "nation", "");
                if (nation.length > 0)
                {
                    flagSprite.loadGraphic(Paths.image(nation));
                    flagSprite.setGraphicSize(86, 54);
                    flagSprite.updateHitbox();
                    flagSprite.setPosition(590, 160);
                    flagSprite.visible = true;
                }
                var role = field(entry, "role", "");
                var quote = field(entry, "quote", "");
                detailText.text = role;
                if (quote.length > 0) detailText.text += "\n\n“" + quote + "”";
                var socials:Array<String> = [];
                var twitter = field(entry, "twitter", "");
                var youtube = field(entry, "youtube", "");
                var discord = field(entry, "discord", "");
                var kofi = field(entry, "kofi", "");
                if (twitter.length > 0) socials.push("X: " + twitter);
                if (youtube.length > 0) socials.push("YOUTUBE: " + youtube);
                if (discord.length > 0) socials.push("DISCORD: " + discord);
                if (kofi.length > 0) socials.push("KO-FI: " + kofi);
                if (socials.length > 0) detailText.text += "\n\n" + socials.join("\n");
                statusText.text = field(entry, "section", "CREDITS");
        }
    }

    function setPreview(path:String, fallback:String, x:Float, y:Float, maxWidth:Float, maxHeight:Float):Void
    {
        var chosen = path.length > 0 ? path : fallback;
        if (chosen.length == 0)
        {
            previewSprite.visible = false;
            return;
        }
        try
        {
            previewSprite.loadGraphic(Paths.image(chosen));
        }
        catch (error:Dynamic)
        {
            if (fallback.length == 0)
            {
                previewSprite.visible = false;
                return;
            }
            previewSprite.loadGraphic(Paths.image(fallback));
        }
        var scale = Math.min(maxWidth / previewSprite.frameWidth, maxHeight / previewSprite.frameHeight);
        if (scale <= 0 || Math.isNaN(scale)) scale = 1;
        previewSprite.scale.set(scale, scale);
        previewSprite.updateHitbox();
        previewSprite.setPosition(x + (maxWidth - previewSprite.width) * 0.5,
            y + (maxHeight - previewSprite.height) * 0.5);
        previewSprite.visible = true;
    }

    #if ACHIEVEMENTS_ALLOWED
    function registerAchievements():Void
    {
        Achievements.load();
        var raw:String = Paths.getTextFromFile("data/sonicexe-extras-achievements.json");
        if (raw == null || raw.length == 0) return;
        try
        {
            var payload:Dynamic = Json.parse(raw);
            var catalogue:Array<Dynamic> = cast Reflect.field(payload, "entries");
            if (catalogue == null) return;
            for (entry in catalogue)
            {
                var id = field(entry, "id", "");
                if (id.length == 0 || Achievements.exists(id)) continue;
                Achievements.createAchievement(id, {
                    name: field(entry, "name", id),
                    description: field(entry, "description", ""),
                    hidden: boolField(entry, "secret", false)
                });
            }
        }
        catch (error:Dynamic)
        {
            trace("Could not register EXEUNOFFICIAL achievements: " + error);
        }
    }

    function unlockAchievement(id:String):Void
    {
        if (Achievements.exists(id) && !Achievements.isUnlocked(id))
            Achievements.unlock(id, false);
    }

    function hasSongScore(song:String):Bool
    {
        var base = Paths.formatToSongPath(song);
        for (scoreKey in Highscore.songScores.keys())
        {
            var score = Highscore.songScores.get(scoreKey);
            if (score <= 0) continue;
            if (scoreKey == base || scoreKey.indexOf(base + "-") == 0) return true;
        }
        return false;
    }

    function syncDerivedAchievements():Void
    {
        // Main Story achievement: all four official chapters must have scores
        // on any saved difficulty.
        var storySongs = ["too-slow", "you-cant-run", "triple-trouble", "final-escape"];
        var storyComplete = true;
        for (song in storySongs)
            if (!hasSongScore(song)) storyComplete = false;
        if (storyComplete) unlockAchievement("xeno");

        // D.A. Garden achievement is checked against every song imported into
        // this build, including Yourself, but never counts an unimported track.
        var gardenRaw = Paths.getTextFromFile("data/sonicexe-extras-dagarden.json");
        if (gardenRaw != null && gardenRaw.length > 0)
        {
            try
            {
                var payload:Dynamic = Json.parse(gardenRaw);
                var garden:Array<Dynamic> = cast Reflect.field(payload, "entries");
                var complete = garden != null && garden.length > 0;
                if (complete)
                    for (songEntry in garden)
                        if (!hasSongScore(field(songEntry, "song", ""))) complete = false;
                if (complete) unlockAchievement("dagarden");
            }
            catch (error:Dynamic) trace("Could not check D.A. Garden achievement: " + error);
        }

        var highRankCount = 0;
        var perfectFound = false;
        for (songKey in Highscore.songRating.keys())
        {
            var rating = Highscore.songRating.get(songKey);
            if (rating >= 0.90) highRankCount++;
            if (rating >= 1.0) perfectFound = true;
        }
        if (highRankCount >= 5) unlockAchievement("super");
        if (perfectFound) unlockAchievement("hyper");
    }
    #end

    function activateEntry():Void
    {
        if (entries.length == 0 || selected < 0 || selected >= entries.length) return;
        var entry:Dynamic = entries[selected];

        switch (category)
        {
            case "dagarden":
                var song = field(entry, "song", "");
                if (song.length > 0)
                {
                    if (activePreviewSong == song && FlxG.sound.music != null)
                    {
                        if (FlxG.sound.music.playing) FlxG.sound.music.pause();
                        else FlxG.sound.music.resume();
                    }
                    else if (!previewLoading)
                    {
                        if (FlxG.sound.music != null) FlxG.sound.music.stop();
                        var requestedSong = song;
                        var token = ++previewLoadToken;
                        previewLoading = true;
                        statusText.text = "LOADING " + requestedSong.toUpperCase() + "...";
                        LoadingState.loadSongAudio(requestedSong, false, function():Void
                        {
                            if (token != previewLoadToken) return;
                            previewLoading = false;
                            activePreviewSong = requestedSong;
                            FlxG.sound.playMusic(Paths.inst(requestedSong), 0.82, false);
                            refreshSelection();
                        }, function(error:Dynamic):Void
                        {
                            if (token != previewLoadToken) return;
                            previewLoading = false;
                            activePreviewSong = "";
                            statusText.text = "COULD NOT LOAD THIS INSTRUMENTAL: " + Std.string(error);
                        });
                    }
                    refreshSelection();
                }
            case "cutscenes":
                var clip:String = field(entry, "path", "");
                if (clip.length > 0)
                {
                    if (FlxG.sound.music != null) FlxG.sound.music.stop();
                    #if web
                    WebVideoCutscene.start(clip, function():Void {});
                    #else
                    statusText.text = "CUTSCENE PLAYBACK IS AVAILABLE IN THE BROWSER BUILD.";
                    #end
                }
            default:
                // Bios, Achievements and Credits are browsed from their original data.
        }
    }

    function changeSelection(change:Int):Void
    {
        if (entries.length == 0) return;
        selected = (selected + change + entries.length) % entries.length;
        selectedVariant = 0;
        FlxG.sound.play(Paths.sound("scrollMenu"));
        refreshSelection();
    }

    function changeVariant(change:Int):Void
    {
        if (category != "bios" || entries.length == 0) return;
        var variants:Dynamic = Reflect.field(entries[selected], "variants");
        if (variants == null) return;
        var values:Array<Dynamic> = cast variants;
        if (values.length < 2) return;
        selectedVariant = (selectedVariant + change + values.length) % values.length;
        FlxG.sound.play(Paths.sound("scrollMenu"));
        refreshSelection();
    }

    override function update(elapsed:Float):Void
    {
        super.update(elapsed);
        if (controls.UI_UP_P) changeSelection(-1);
        if (controls.UI_DOWN_P) changeSelection(1);
        if (controls.UI_LEFT_P) changeVariant(-1);
        if (controls.UI_RIGHT_P) changeVariant(1);
        if (controls.ACCEPT) activateEntry();

        if (FlxG.mouse.justPressed)
        {
            for (i in 0...listBoxes.length)
            {
                if (!listBoxes[i].visible || !FlxG.mouse.overlaps(listBoxes[i])) continue;
                var first:Int = Std.int(Math.max(0, Math.min(selected - 4, entries.length - listLabels.length)));
                var clickedIndex = first + i;
                if (clickedIndex >= 0 && clickedIndex < entries.length)
                {
                    if (selected == clickedIndex) activateEntry();
                    else changeSelection(clickedIndex - selected);
                }
                break;
            }
        }

        if (controls.BACK)
        {
            FlxG.sound.play(Paths.sound("cancelMenu"));
            previewLoadToken++;
            previewLoading = false;
            if (activePreviewSong.length > 0 && FlxG.sound.music != null) FlxG.sound.music.stop();
            MusicBeatState.switchState(new SonicEXEExtrasState());
        }
    }
}
