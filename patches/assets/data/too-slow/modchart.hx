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
var tooSlowDialogue:FlxSprite;
var tooSlowGodLyrics:FlxSprite;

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

    // Original Too Slow dialogue/lyric atlases used by the source lyrics.lua.
    tooSlowDialogue = new FlxSprite();
    tooSlowDialogue.frames = Paths.getSparrowAtlas("slow/dialogue");
    tooSlowDialogue.animation.addByPrefix("idle", "idle", 25, false);
    tooSlowDialogue.animation.play("idle", true);
    tooSlowDialogue.scale.set(5, 5);
    tooSlowDialogue.updateHitbox();
    tooSlowDialogue.screenCenter();
    tooSlowDialogue.x -= 25;
    tooSlowDialogue.y -= 90;
    tooSlowDialogue.antialiasing = false;
    tooSlowDialogue.cameras = [game.camOther];
    tooSlowDialogue.visible = false;
    game.add(tooSlowDialogue);

    tooSlowGodLyrics = new FlxSprite(0, FlxG.height * (ClientPrefs.data.downScroll ? 0.6 : 0.2));
    tooSlowGodLyrics.frames = Paths.getSparrowAtlas("slow/lyricgod");
    tooSlowGodLyrics.animation.addByPrefix("i", "i", 0, false);
    tooSlowGodLyrics.animation.addByPrefix("am", "am", 0, false);
    tooSlowGodLyrics.animation.addByPrefix("god", "god", 0, false);
    tooSlowGodLyrics.animation.play("god", true);
    tooSlowGodLyrics.x = (FlxG.width - tooSlowGodLyrics.width) / 2;
    tooSlowGodLyrics.cameras = [game.camOther];
    tooSlowGodLyrics.visible = false;
    game.add(tooSlowGodLyrics);
}

function onCountdownStarted():Void {
    if (game.strumLineNotes == null) return;
    var hiddenY:Float = ClientPrefs.data.downScroll ? 800 : -400;
    for (strumIndex in 0...game.strumLineNotes.members.length) {
        var strum = game.strumLineNotes.members[strumIndex];
        if (strum != null) strum.y = hiddenY;
    }
}

function onSongStart():Void {
    if (blackGraphicGame != null) {
        FlxTween.tween(blackGraphicGame, {alpha: 0}, 4, {ease: FlxEase.linear});
    }
}

function onEvent(name:Dynamic, value1:Dynamic, value2:Dynamic, strumTime:Dynamic):Void {
    var eventName = Std.string(name);
    var mode = Std.string(value1);
    var argument = Std.string(value2);

    // The source lyrics.lua listens for a separate tooslowlyric event.
    if (eventName == "tooslowlyric") {
        switch (argument) {
            case "xd":
                if (tooSlowDialogue != null) {
                    tooSlowDialogue.visible = true;
                    tooSlowDialogue.alpha = 1;
                    tooSlowDialogue.animation.play("idle", true);
                }
            case "i":
                if (tooSlowDialogue != null) tooSlowDialogue.visible = false;
                if (tooSlowGodLyrics != null) {
                    FlxTween.cancelTweensOf(tooSlowGodLyrics);
                    tooSlowGodLyrics.visible = true;
                    tooSlowGodLyrics.alpha = 1;
                    tooSlowGodLyrics.animation.play("i", true);
                }
            case "am", "god":
                if (tooSlowGodLyrics != null) tooSlowGodLyrics.animation.play(argument, true);
            case "endlyrics":
                if (tooSlowGodLyrics != null) {
                    FlxTween.cancelTweensOf(tooSlowGodLyrics);
                    FlxTween.tween(tooSlowGodLyrics, {alpha: 0}, Conductor.crochet / 250 / game.playbackRate);
                }
            default:
        }
        return;
    }
    if (eventName != "tooSlowEvents") return;

    switch (mode) {
        case "tweenObject":
            var values = argument.split(",");
            if (values.length >= 3) {
                var objectName = StringTools.trim(values[0]);
                var targetAlpha = Std.parseFloat(StringTools.trim(values[1]));
                var duration = Std.parseFloat(StringTools.trim(values[2]));
                var target:Dynamic = null;
                switch (objectName) {
                    case "camHUD": target = game.camHUD;
                    case "BlackGraphicGame": target = blackGraphicGame;
                    case "BlackGraphicBehind": target = blackGraphicBehind;
                    case "RedGraphicGameBlendADD": target = redGraphicGameBlendADD;
                    default: target = getVar(objectName);
                }
                if (target != null && !Math.isNaN(targetAlpha) && !Math.isNaN(duration)) {
                    FlxTween.cancelTweensOf(target);
                    FlxTween.tween(target, {alpha: targetAlpha}, Math.max(0.001, duration));
                }
            }
        case "darkBG":
            var darken = argument == "true";
            if (blackGraphicBehind != null) {
                FlxTween.cancelTweensOf(blackGraphicBehind);
                FlxTween.tween(blackGraphicBehind, {alpha: darken ? 0.7 : 0}, darken ? 0.9 : 0.5);
            }
            var frontSpriteNames:Array<String> = ["b1_front", "ojos_tails", "eggman"];
            for (spriteIndex in 0...frontSpriteNames.length) {
                var spriteName:String = frontSpriteNames[spriteIndex];
                var sprite:Dynamic = getVar(spriteName);
                if (sprite != null) {
                    FlxTween.cancelTweensOf(sprite);
                    FlxTween.tween(sprite, {alpha: darken ? 0.4 : 1}, darken ? 0.9 : 0.5);
                }
            }
        case "revealNotes":
            var playerSide:Bool = argument == "player";
            var noteGroup:Dynamic = playerSide ? game.playerStrums : game.opponentStrums;
            for (noteIndex in 0...4) {
                if (noteIndex >= noteGroup.members.length) break;
                var strum = noteGroup.members[noteIndex];
                var baseIndex:Int = playerSide ? noteIndex + 4 : noteIndex;
                if (strum != null && baseIndex < tooSlowBaseY.length) {
                    FlxTween.cancelTweensOf(strum);
                    FlxTween.tween(strum, {y: tooSlowBaseY[baseIndex]}, 2.6 + noteIndex * 0.1, {ease: FlxEase.smootherStepOut});
                }
            }
        case "revealHUD":
            if (game.iconP1 != null) game.iconP1.alpha = 1;
            if (game.iconP2 != null) game.iconP2.alpha = 1;
            if (game.healthBar != null) game.healthBar.alpha = 1;
            if (game.healthBarBG != null) game.healthBarBG.alpha = 1;
            if (game.scoreTxt != null) game.scoreTxt.alpha = 1;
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
        var stepMotion:Bool = false;
        if (step >= 789 && step < 923) { y += 5 * Math.sin((beat + i * 0.25) * Math.PI); stepMotion = true; }
        if (step >= 924 && step < 1048) { y -= 5 * Math.sin((beat + i * 0.25) * Math.PI); stepMotion = true; }
        if (step >= 1049 && step < 1176) { x += 2 * Math.sin((beat + i * 0.25) * Math.PI); stepMotion = true; }
        if (step >= 1177 && step < 1959) { x -= 6 * Math.sin((beat + i * 0.25) * Math.PI); stepMotion = true; }

        if (tooSlowWaveX) x += Math.cos(Conductor.songPosition / tooSlowWaveSpeed + i) * (tooSlowWaveIntensity * 30);
        if (tooSlowWaveY) y += Math.sin(Conductor.songPosition / tooSlowWaveSpeed + i) * (tooSlowWaveIntensity * 30);
        if (stepMotion || tooSlowWaveX || tooSlowWaveY) {
            strum.x = x;
            strum.y = y;
        }
    }
    if ((step >= 760 && step < 786) || (step >= 1392 && step < 1428)) {
        game.camGame.zoom = FlxMath.lerp(game.camGame.zoom, 1.2, Math.min(1, elapsed * 8));
    } else if (game.camGame.zoom > game.defaultCamZoom) {
        game.camGame.zoom = FlxMath.lerp(game.camGame.zoom, game.defaultCamZoom, Math.min(1, elapsed * 8));
    }
}
