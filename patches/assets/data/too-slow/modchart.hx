// Browser-safe Too Slow song script.
// Keeps the EXE stage's opening blackout and the source chart's named
// Set Property targets available in the HTML5 build.
import openfl.display.BlendMode;

var tooSlowBaseX:Array<Float> = [];
var tooSlowBaseY:Array<Float> = [];
var blackGraphicGame:FlxSprite;
var blackGraphicBehind:FlxSprite;
var redGraphicGameBlendADD:FlxSprite;
var tooSlowWaveX:Bool = false;
var tooSlowWaveY:Bool = false;
var tooSlowWaveIntensity:Float = 0.2;
var tooSlowWaveSpeed:Float = 250;

function onCreatePost():Void {
    tooSlowBaseX = [];
    tooSlowBaseY = [];
    if (game.strumLineNotes != null) {
        for (strumIndex in 0...game.strumLineNotes.members.length) {
            var strum = game.strumLineNotes.members[strumIndex];
            if (strum != null) {
                tooSlowBaseX.push(strum.x);
                tooSlowBaseY.push(strum.y);
            }
        }
    }

    // The original Lua song script creates these named sprites. Register them
    // as PlayState variables so the chart's built-in Set Property events can
    // still address BlackGraphicGame.alpha and BlackGraphicBehind.alpha.
    blackGraphicGame = new FlxSprite(0, 0);
    blackGraphicGame.makeGraphic(FlxG.width, FlxG.height, 0xFF000000);
    blackGraphicGame.scrollFactor.set(0, 0);
    blackGraphicGame.cameras = [game.camGame];
    blackGraphicGame.alpha = 1;
    game.add(blackGraphicGame);
    setVar("BlackGraphicGame", blackGraphicGame);

    blackGraphicBehind = new FlxSprite(-FlxG.width, -FlxG.height);
    blackGraphicBehind.makeGraphic(FlxG.width * 3, FlxG.height * 3, 0xFF000000);
    blackGraphicBehind.scrollFactor.set(1, 1);
    blackGraphicBehind.alpha = 0;
    var behindIndex = game.members.indexOf(game.gfGroup);
    if (behindIndex >= 0) game.insert(behindIndex, blackGraphicBehind);
    else game.add(blackGraphicBehind);
    setVar("BlackGraphicBehind", blackGraphicBehind);

    redGraphicGameBlendADD = new FlxSprite(0, 0);
    redGraphicGameBlendADD.makeGraphic(FlxG.width, FlxG.height, 0xFFFF0000);
    redGraphicGameBlendADD.scrollFactor.set(0, 0);
    redGraphicGameBlendADD.cameras = [game.camGame];
    redGraphicGameBlendADD.blend = BlendMode.ADD;
    redGraphicGameBlendADD.alpha = 0;
    game.add(redGraphicGameBlendADD);
    setVar("RedGraphicGameBlendADD", redGraphicGameBlendADD);
}

function onSongStart():Void {
    if (blackGraphicGame != null) {
        FlxTween.tween(blackGraphicGame, {alpha: 0}, 4, {ease: FlxEase.linear});
    }
}

function onEvent(name:Dynamic, value1:Dynamic, value2:Dynamic, strumTime:Dynamic):Void {
    if (Std.string(name) != "tooSlowEvents") return;

    var mode = Std.string(value1);
    var argument = Std.string(value2);

    switch (mode) {
        case "darkBG":
            var darken = argument == "true";
            if (blackGraphicBehind != null) {
                FlxTween.cancelTweensOf(blackGraphicBehind);
                FlxTween.tween(blackGraphicBehind, {alpha: darken ? 0.7 : 0}, darken ? 0.9 : 0.5);
            }
            for (spriteName in ["b1_front", "ojos_tails", "eggman"]) {
                var sprite:Dynamic = getVar(spriteName);
                if (sprite != null) {
                    FlxTween.cancelTweensOf(sprite);
                    FlxTween.tween(sprite, {alpha: darken ? 0.4 : 1}, darken ? 0.9 : 0.5);
                }
            }
        case "redGraphicTween":
            var showRed = argument == "true";
            if (redGraphicGameBlendADD != null) {
                FlxTween.cancelTweensOf(redGraphicGameBlendADD);
                FlxTween.tween(redGraphicGameBlendADD, {alpha: showRed ? 0.8 : 0}, showRed ? 5 : 0.5);
            }
        case "notesMovement":
            tooSlowWaveX = argument == "x";
            tooSlowWaveY = argument == "y";
        case "setModchartSettings":
            var values = argument.split(",");
            if (values.length > 0) {
                var nextIntensity = Std.parseFloat(StringTools.trim(values[0]));
                if (!Math.isNaN(nextIntensity)) tooSlowWaveIntensity = nextIntensity;
            }
            if (values.length > 1) {
                var nextSpeed = Std.parseFloat(StringTools.trim(values[1]));
                if (!Math.isNaN(nextSpeed) && nextSpeed != 0) tooSlowWaveSpeed = nextSpeed;
            }
        case "revealHUD":
            if (game.iconP1 != null) game.iconP1.alpha = 1;
            if (game.iconP2 != null) game.iconP2.alpha = 1;
            if (game.healthBar != null) game.healthBar.alpha = 1;
            if (game.scoreTxt != null) game.scoreTxt.alpha = 1;
        case "flashBack":
            // The stage's own HScript handles the flashback art and shaders.
        default:
    }
}

function onUpdate(elapsed:Float):Void {
    if (tooSlowBaseY.length == 0 || game.strumLineNotes == null) return;
    var beat:Float = (Conductor.songPosition / 1000) * (Conductor.bpm / 84);
    var step:Int = game.curStep;
    for (i in 0...tooSlowBaseY.length) {
        if (i >= game.strumLineNotes.members.length) break;
        var strum = game.strumLineNotes.members[i];
        if (strum == null) continue;
        var x:Float = tooSlowBaseX[i];
        var y:Float = tooSlowBaseY[i];
        if (step >= 789 && step < 923) y += 5 * Math.sin((beat + i * 0.25) * Math.PI);
        if (step >= 924 && step < 1048) y -= 5 * Math.sin((beat + i * 0.25) * Math.PI);
        if (step >= 1049 && step < 1176) x += 2 * Math.sin((beat + i * 0.25) * Math.PI);
        if (step >= 1177 && step < 1959) x -= 6 * Math.sin((beat + i * 0.25) * Math.PI);

        if (tooSlowWaveX) x += Math.cos(Conductor.songPosition / tooSlowWaveSpeed + i) * (tooSlowWaveIntensity * 30);
        if (tooSlowWaveY) y += Math.sin(Conductor.songPosition / tooSlowWaveSpeed + i) * (tooSlowWaveIntensity * 30);
        strum.x = x;
        strum.y = y;
    }
    if ((step >= 760 && step < 786) || (step >= 1392 && step < 1428)) {
        game.camGame.zoom = FlxMath.lerp(game.camGame.zoom, 1.2, Math.min(1, elapsed * 8));
    } else if (game.camGame.zoom > game.defaultCamZoom) {
        game.camGame.zoom = FlxMath.lerp(game.camGame.zoom, game.defaultCamZoom, Math.min(1, elapsed * 8));
    }
}
