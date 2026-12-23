package states;

import flixel.FlxG;
import flixel.FlxSprite;
import flixel.text.FlxText;
import flixel.text.FlxText.FlxTextBorderStyle;
import flixel.util.FlxColor;

class SonicEXEExtrasState extends MusicBeatState
{
    var options:Array<String> = [
        "CHARACTER BIOS",
        "D.A. GARDEN",
        "CUTSCENES",
        "ACHIEVEMENTS",
        "ENCORE SONGS",
        "CREDITS"
    ];
    var optionLabels:Array<FlxText> = [];
    var optionBoxes:Array<FlxSprite> = [];
    var selected:Int = 0;
    var selector:FlxSprite;
    var arrow:FlxSprite;
    var disco:FlxSprite;
    var renders:Array<FlxSprite> = [];

    override function create():Void
    {
        super.create();
        FlxG.mouse.visible = true;
        FlxG.sound.playMusic(Paths.music("menu"), 0.72, true);

        // Keep the original EXE red palette and use the original hub art.
        var bg:FlxSprite = new FlxSprite().makeGraphic(FlxG.width, FlxG.height, 0xFFBD0033);
        bg.scrollFactor.set();
        add(bg);

        var rightShade:FlxSprite = new FlxSprite(FlxG.width * 0.52, 0)
            .makeGraphic(Std.int(FlxG.width * 0.48), FlxG.height, 0x6657000B);
        rightShade.scrollFactor.set();
        add(rightShade);

        var checker:FlxSprite = new FlxSprite().makeGraphic(FlxG.width, FlxG.height, 0x00000000);
        checker.scrollFactor.set();
        add(checker);

        var logo:FlxSprite = new FlxSprite(44, 38).loadGraphic(Paths.image("sonicexe-extras/hub/extras"));
        logo.scale.set(0.18, 0.18);
        logo.updateHitbox();
        logo.scrollFactor.set();
        add(logo);

        // The five original Extras renders are Sparrow animations, not flat images.
        addRender("3", "characters instancia");
        addRender("2", "xaf instancia");
        addRender("1", "cutscene instancia");
        addRender("5", "oro instancia");
        addRender("6", "quien instancia");

        for (i in 0...options.length)
        {
            var box:FlxSprite = new FlxSprite(38, 160 + i * 61)
                .loadGraphic(Paths.image("sonicexe-extras/hub/boxextras"));
            box.setGraphicSize(440, 52);
            box.updateHitbox();
            box.scrollFactor.set();
            optionBoxes.push(box);
            add(box);

            var label:FlxText = new FlxText(55, 166 + i * 61, 405, options[i], 24);
            label.setFormat(Paths.font("sonichud.ttf"), 24, FlxColor.WHITE, LEFT,
                FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
            label.scrollFactor.set();
            optionLabels.push(label);
            add(label);
        }

        selector = new FlxSprite().loadGraphic(Paths.image("sonicexe-extras/hub/select"));
        selector.setGraphicSize(455, 58);
        selector.updateHitbox();
        selector.scrollFactor.set();
        add(selector);

        arrow = new FlxSprite().loadGraphic(Paths.image("sonicexe-extras/hub/arrow"));
        arrow.setGraphicSize(32, 32);
        arrow.updateHitbox();
        arrow.scrollFactor.set();
        add(arrow);

        disco = new FlxSprite(48, FlxG.height - 170).loadGraphic(Paths.image("sonicexe-extras/hub/disco"));
        disco.scale.set(0.29, 0.29);
        disco.updateHitbox();
        disco.scrollFactor.set();
        add(disco);

        var description:FlxText = new FlxText(510, FlxG.height - 112, FlxG.width - 550,
            "THE EXEUNOFFICIAL EXTRAS COLLECTION", 17);
        description.setFormat(Paths.font("sonichud.ttf"), 17, 0xFFFFDDE1, LEFT,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        description.scrollFactor.set();
        add(description);

        var help:FlxText = new FlxText(0, FlxG.height - 34, FlxG.width,
            "UP / DOWN: SELECT     ENTER: OPEN     ESC: BACK", 14);
        help.setFormat(Paths.font("sonichud.ttf"), 14, FlxColor.WHITE, CENTER,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        help.scrollFactor.set();
        add(help);

        changeSelection(0);
    }

    function changeSelection(change:Int):Void
    {
        selected = (selected + change + options.length) % options.length;
        for (i in 0...optionLabels.length)
        {
            var active:Bool = i == selected;
            optionLabels[i].color = active ? FlxColor.WHITE : 0xFFE3B6BC;
            optionLabels[i].alpha = active ? 1.0 : 0.78;
            optionLabels[i].scale.set(active ? 1.04 : 1.0, active ? 1.04 : 1.0);
            optionLabels[i].updateHitbox();
        }

        selector.setPosition(optionBoxes[selected].x - 8, optionBoxes[selected].y - 3);
        arrow.setPosition(optionBoxes[selected].x + optionBoxes[selected].width - 2,
            optionBoxes[selected].y + (optionBoxes[selected].height - arrow.height) * 0.5);
        refreshRender();
        if (change != 0) FlxG.sound.play(Paths.sound("scrollMenu"));
    }

    function addRender(sheet:String, prefix:String):Void
    {
        var sprite:FlxSprite = new FlxSprite(750, 120);
        sprite.frames = Paths.getSparrowAtlas("sonicexe-extras/renders/" + sheet);
        sprite.animation.addByPrefix("loop", prefix, 24, true);
        sprite.animation.play("loop", true);
        sprite.scale.set(0.30, 0.30);
        sprite.updateHitbox();
        sprite.scrollFactor.set();
        sprite.visible = false;
        sprite.active = false;
        renders.push(sprite);
        add(sprite);
    }

    function refreshRender():Void
    {
        if (renders.length == 0) return;
        var renderIndex = selected >= renders.length ? renders.length - 1 : selected;
        for (i in 0...renders.length)
        {
            var active = i == renderIndex;
            renders[i].visible = active;
            renders[i].active = active;
            renders[i].alpha = active ? 1.0 : 0.0;
        }
    }

    function openSelection():Void
    {
        FlxG.sound.play(Paths.sound("confirmMenu"));
        switch (selected)
        {
            case 0: MusicBeatState.switchState(new SonicEXEExtrasBrowserState("bios", "CHARACTER BIOS"));
            case 1: MusicBeatState.switchState(new SonicEXEExtrasBrowserState("dagarden", "D.A. GARDEN"));
            case 2: MusicBeatState.switchState(new SonicEXEExtrasBrowserState("cutscenes", "CUTSCENES"));
            case 3: MusicBeatState.switchState(new SonicEXEExtrasBrowserState("achievements", "ACHIEVEMENTS"));
            case 4:
                FreeplayState.sonicExeCustomSongMode = false;
                FreeplayState.sonicExeEncoreMode = true;
                MusicBeatState.switchState(new FreeplayState());
            case 5: MusicBeatState.switchState(new SonicEXEExtrasBrowserState("credits", "CREDITS"));
        }
    }

    override function update(elapsed:Float):Void
    {
        super.update(elapsed);
        if (disco != null) disco.angle += elapsed * 70;
        if (controls.UI_UP_P) changeSelection(-1);
        if (controls.UI_DOWN_P) changeSelection(1);
        if (controls.ACCEPT) openSelection();

        if (FlxG.mouse.justPressed)
        {
            for (i in 0...optionBoxes.length)
            {
                if (!FlxG.mouse.overlaps(optionBoxes[i])) continue;
                if (selected == i) openSelection();
                else changeSelection(i - selected);
                break;
            }
        }

        if (controls.BACK)
        {
            FlxG.sound.play(Paths.sound("cancelMenu"));
            MusicBeatState.switchState(new MainMenuState());
        }
    }
}
