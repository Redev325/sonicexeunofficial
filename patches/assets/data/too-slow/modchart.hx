// Browser-safe Too Slow song script.
// Keeps the EXE stage's opening blackout and the source chart's named
// Set Property targets available in the HTML5 build.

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
var tooSlowStatic:FlxSprite;
var cinematicUpperBar:FlxSprite;
var cinematicLowerBar:FlxSprite;

function parseTooSlowNumber(value:Dynamic):Float {
    var text:String = StringTools.trim(Std.string(value));
    if (text.length == 0) return Math.NaN;

    var sign:Float = 1;
    var start:Int = 0;
    if (text.charAt(0) == "-") { sign = -1; start = 1; }
    else if (text.charAt(0) == "+") { start = 1; }

    var result:Float = 0;
    var decimalPlace:Float = 0.1;
    var inFraction:Bool = false;
    var hasDigit:Bool = false;

    for (index in start...text.length) {
        var character:String = text.charAt(index);
        if (character == ".") {
            if (inFraction) return Math.NaN;
            inFraction = true;
        } else {
            var digit:Int = -1;
            switch (character) {
                case "0": digit = 0;
                case "1": digit = 1;
                case "2": digit = 2;
                case "3": digit = 3;
                case "4": digit = 4;
                case "5": digit = 5;
                case "6": digit = 6;
                case "7": digit = 7;
                case "8": digit = 8;
                case "9": digit = 9;
                default: return Math.NaN;
            }
            hasDigit = true;
            if (inFraction) {
                result += digit * decimalPlace;
                decimalPlace *= 0.1;
            } else {
                result = result * 10 + digit;
            }
        }
    }
    return hasDigit ? result * sign : Math.NaN;
}

function onCreatePost():Void {
    tooSlowBaseX = [];
    tooSlowBaseY = [];
    // Match the source songScript.lua until its revealHUD event.
    if (game.iconP1 != null) game.iconP1.alpha = 0;
    if (game.iconP2 != null) game.iconP2.alpha = 0;
    if (game.healthBar != null) game.healthBar.alpha = 0;
    if (game.scoreTxt != null) game.scoreTxt.alpha = 0;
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
    // This is a full-screen darkening layer, not a foreground panel.
    // Put it beneath the stage artwork; inserting at gfGroup placed it above
    // the backgrounds and produced a hard rectangular cutoff during flashback.
    game.insert(0, blackGraphicBehind);
    setVar("BlackGraphicBehind", blackGraphicBehind);

    redGraphicGameBlendADD = new FlxSprite(0, 0);
    redGraphicGameBlendADD.makeGraphic(FlxG.width, FlxG.height, 0xFFFF0000);
    redGraphicGameBlendADD.scrollFactor.set(0, 0);
    redGraphicGameBlendADD.cameras = [game.camGame];
    redGraphicGameBlendADD.blend = "add";
    redGraphicGameBlendADD.alpha = 0;
    game.add(redGraphicGameBlendADD);
    setVar("RedGraphicGameBlendADD", redGraphicGameBlendADD);

    // Source "Cinematics (With HUD)" event bars. The original custom Lua
    // creates these off-screen on camOther and animates them around dialogue.
    cinematicUpperBar = new FlxSprite(-110, -350);
    cinematicUpperBar.makeGraphic(1500, 350, 0xFF000000);
    cinematicUpperBar.cameras = [game.camOther];
    game.add(cinematicUpperBar);

    cinematicLowerBar = new FlxSprite(-110, FlxG.height);
    cinematicLowerBar.makeGraphic(1500, 350, 0xFF000000);
    cinematicLowerBar.cameras = [game.camOther];
    game.add(cinematicLowerBar);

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

    // Original TooSlowStatic custom event.
    tooSlowStatic = new FlxSprite(0, 0);
    tooSlowStatic.frames = Paths.getSparrowAtlas("slow/screenstatic");
    tooSlowStatic.animation.addByPrefix("idle", "screenSTATIC", 24, true);
    tooSlowStatic.animation.play("idle", true);
    tooSlowStatic.alpha = 0;
    tooSlowStatic.cameras = [game.camOther];
    game.add(tooSlowStatic);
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

    // Original Cinematics (With HUD) event: animate the letterbox bars while
    // leaving the gameplay HUD visible, as in the source cutscene sequence.
    if (eventName == "Cinematics (With HUD)") {
        var duration:Float = parseTooSlowNumber(value1);
        var distance:Float = parseTooSlowNumber(value2);
        if ((duration == duration) && (distance == distance)) {
            var targetUpperY:Float = distance > 0 ? -350 + distance : -350;
            var targetLowerY:Float = distance > 0 ? FlxG.height - distance : FlxG.height;
            var ease = distance > 0 ? FlxEase.quadOut : FlxEase.quadIn;
            FlxTween.cancelTweensOf(cinematicUpperBar);
            FlxTween.cancelTweensOf(cinematicLowerBar);
            FlxTween.tween(cinematicUpperBar, {y: targetUpperY}, Math.max(0.001, duration), {ease: ease});
            FlxTween.tween(cinematicLowerBar, {y: targetLowerY}, Math.max(0.001, duration), {ease: ease});
        }
        return;
    }

    // Match the original TooSlowStatic event and hide the animation when
    // its original sound finishes, respecting the flashing-lights preference.
    if (eventName == "TooSlowStatic") {
        if (ClientPrefs.data.flashing && tooSlowStatic != null) {
            tooSlowStatic.animation.play("idle", true);
            tooSlowStatic.alpha = 0.5;
            FlxG.sound.play(Paths.sound("staticBUZZ"), 1, false, null, true, function() {
                if (tooSlowStatic != null) tooSlowStatic.alpha = 0;
            });
        }
        return;
    }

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
                var targetAlpha = parseTooSlowNumber(values[1]);
                var duration = parseTooSlowNumber(values[2]);
                var target:Dynamic = null;
                switch (objectName) {
                    case "camHUD": target = game.camHUD;
                    case "BlackGraphicGame": target = blackGraphicGame;
                    case "BlackGraphicBehind": target = blackGraphicBehind;
                    case "RedGraphicGameBlendADD": target = redGraphicGameBlendADD;
                    default: target = getVar(objectName);
                }
                if (target != null && (targetAlpha == targetAlpha) && (duration == duration)) {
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
        case "redGraphicTween":
            var showRed = argument == "true";
            if (redGraphicGameBlendADD != null) {
                FlxTween.cancelTweensOf(redGraphicGameBlendADD);
                FlxTween.tween(redGraphicGameBlendADD, {alpha: showRed ? 0.8 : 0}, showRed ? 5 : 0.5);
            }
        case "notesMovement":
            tooSlowWaveX = argument == "x";
            tooSlowWaveY = argument == "y";
            if (tooSlowWaveX && game.strumLineNotes != null) {
                for (strumIndex in 0...game.strumLineNotes.members.length) {
                    var strum = game.strumLineNotes.members[strumIndex];
                    if (strum != null && strumIndex < tooSlowBaseY.length) {
                        FlxTween.cancelTweensOf(strum);
                        FlxTween.tween(strum, {y: tooSlowBaseY[strumIndex]}, 0.9, {ease: FlxEase.circOut});
                    }
                }
            }
        case "revealHUD":
            if (game.iconP1 != null) game.iconP1.alpha = 1;
            if (game.iconP2 != null) game.iconP2.alpha = 1;
            if (game.healthBar != null) game.healthBar.alpha = 1;
            if (game.scoreTxt != null) game.scoreTxt.alpha = 1;
        case "setModchartSettings":
            var values = argument.split(",");
            if (values.length > 0) {
                var nextIntensity = parseTooSlowNumber(values[0]);
                if ((nextIntensity == nextIntensity)) tooSlowWaveIntensity = nextIntensity;
            }
            if (values.length > 1) {
                var nextSpeed = parseTooSlowNumber(values[1]);
                if ((nextSpeed == nextSpeed) && nextSpeed != 0) tooSlowWaveSpeed = nextSpeed;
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

function onUpdatePost(elapsed:Float):Void {
    if (!tooSlowWaveX && !tooSlowWaveY) return;
    if (game.strumLineNotes == null) return;

    var count:Int = tooSlowBaseX.length;
    if (count > tooSlowBaseY.length) count = tooSlowBaseY.length;
    if (count > game.strumLineNotes.members.length) count = game.strumLineNotes.members.length;
    if (count > 8) count = 8;

    for (i in 0...count) {
        var strum = game.strumLineNotes.members[i];
        if (strum == null) continue;

        if (tooSlowWaveX) {
            strum.x = tooSlowBaseX[i] + Math.cos(Conductor.songPosition / tooSlowWaveSpeed + i) * (tooSlowWaveIntensity * 30);
        }
        if (tooSlowWaveY) {
            strum.y = tooSlowBaseY[i] + Math.sin(Conductor.songPosition / tooSlowWaveSpeed + i) * (tooSlowWaveIntensity * 30);
        }
    }
}
