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
    var selected:Int = 0;

    override function create():Void
    {
        super.create();
        FlxG.mouse.visible = false;
        FlxG.sound.playMusic(Paths.music("menu"), 0.72, true);

        var bg:FlxSprite = new FlxSprite().loadGraphic(Paths.image("sonicexe-options/bg"));
        bg.setGraphicSize(FlxG.width, FlxG.height);
        bg.updateHitbox();
        bg.scrollFactor.set();
        bg.color = 0xFFB52A32;
        add(bg);

        var shade:FlxSprite = new FlxSprite().makeGraphic(FlxG.width, FlxG.height, 0x99000000);
        shade.scrollFactor.set();
        add(shade);

        var heading:FlxText = new FlxText(0, 35, FlxG.width, "EXTRAS", 38);
        heading.setFormat(Paths.font("sonichud.ttf"), 38, FlxColor.WHITE, CENTER,
            FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
        heading.scrollFactor.set();
        add(heading);

        for (i in 0...options.length)
        {
            var label:FlxText = new FlxText(FlxG.width * 0.18, 125 + i * 68,
                FlxG.width * 0.64, options[i], 27);
            label.setFormat(Paths.font("sonichud.ttf"), 27, FlxColor.WHITE, CENTER,
                FlxTextBorderStyle.OUTLINE, FlxColor.BLACK);
            label.scrollFactor.set();
            optionLabels.push(label);
            add(label);
        }

        var help:FlxText = new FlxText(0, FlxG.height - 45, FlxG.width,
            "UP / DOWN: SELECT     ENTER: OPEN     ESC: BACK", 16);
        help.setFormat(Paths.font("sonichud.ttf"), 16, 0xFFFFC4CC, CENTER,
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
            optionLabels[i].color = active ? FlxColor.WHITE : 0xFFB7A9AB;
            optionLabels[i].alpha = active ? 1.0 : 0.72;
            optionLabels[i].scale.set(active ? 1.06 : 1.0, active ? 1.06 : 1.0);
        }
        if (change != 0) FlxG.sound.play(Paths.sound("scrollMenu"));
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
        if (controls.UI_UP_P) changeSelection(-1);
        if (controls.UI_DOWN_P) changeSelection(1);
        if (controls.ACCEPT) openSelection();
        if (controls.BACK)
        {
            FlxG.sound.play(Paths.sound("cancelMenu"));
            MusicBeatState.switchState(new MainMenuState());
        }
    }
}
