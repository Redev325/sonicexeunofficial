#!/usr/bin/env python3
"""Apply EXEUNOFFICIAL's note-judgement and combo presentation to the HTML5 engine."""
from pathlib import Path
import sys


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"Unofficial rating patch stopped: {label} expected once, found {count}"
        )
    return source.replace(old, new)


def patch_rating(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    source = replace_once(
        source,
        "public var hitWindow:Null<Int> = 0; //ms",
        "public var hitWindow:Null<Float> = 0.0; //ms",
        "use the mod's floating-point hit windows",
    )
    source = replace_once(
        source,
        "public var noteSplash:Bool = true;\n\tpublic var hits:Int = 0;",
        "public var noteSplash:Bool = true;\n\tpublic var hits:Int = 0;\n\tpublic var comboBreak:Bool = false;",
        "add the mod's combo-break judgement property",
    )
    old_default = """\tpublic static function loadDefault():Array<Rating>
\t{
\t\tvar ratingsData:Array<Rating> = [new Rating('sick')]; //highest rating goes first

\t\tvar rating:Rating = new Rating('good');
\t\trating.ratingMod = 0.67;
\t\trating.score = 200;
\t\trating.noteSplash = false;
\t\tratingsData.push(rating);

\t\tvar rating:Rating = new Rating('bad');
\t\trating.ratingMod = 0.34;
\t\trating.score = 100;
\t\trating.noteSplash = false;
\t\tratingsData.push(rating);

\t\tvar rating:Rating = new Rating('shit');
\t\trating.ratingMod = 0;
\t\trating.score = 50;
\t\trating.noteSplash = false;
\t\tratingsData.push(rating);
\t\treturn ratingsData;
\t}"""
    new_default = """\tpublic static function loadDefault():Array<Rating>
\t{
\t\tvar ratingsData:Array<Rating> = [new Rating('sick')]; //highest rating goes first

\t\tvar rating:Rating = new Rating('good');
\t\trating.ratingMod = 0.67;
\t\trating.score = 200;
\t\trating.noteSplash = false;
\t\trating.comboBreak = false;
\t\tratingsData.push(rating);

\t\tvar rating:Rating = new Rating('bad');
\t\trating.ratingMod = 0.34;
\t\trating.score = 100;
\t\trating.noteSplash = false;
\t\trating.comboBreak = true;
\t\tratingsData.push(rating);

\t\tvar rating:Rating = new Rating('shit');
\t\trating.ratingMod = 0;
\t\trating.score = 50;
\t\trating.noteSplash = false;
\t\tratingsData.push(rating);
\t\trating.comboBreak = true;
\t\treturn ratingsData;
\t}"""
    source = replace_once(source, old_default, new_default, "install the official combo-break thresholds")
    path.write_text(source, encoding="utf-8")
    print(f"Applied EXEUNOFFICIAL rating rules to {path}")


def patch_note(path: Path) -> None:
    source = path.read_text(encoding="utf-8")
    source = replace_once(
        source,
        "public var noteWasHit:Bool = false;",
        "public var noteWasHit:Bool = false;\n\n\tpublic var comboBreak:Bool = false;",
        "store whether this note's judgement breaks the combo",
    )
    path.write_text(source, encoding="utf-8")
    print(f"Added EXEUNOFFICIAL combo-break state to {path}")


def patch_play_state(path: Path) -> None:
    source = path.read_text(encoding="utf-8")

    # Keep the official source game's end-of-song rank preset, rather than
    # replacing it with a generic Psych Engine list.
    official_ranks = (
        "['You Suck!', 0.2]",
        "['Shit', 0.4]",
        "['Bad', 0.5]",
        "['Bruh', 0.6]",
        "['Meh', 0.69]",
        "['Nice', 0.7]",
        "['Good', 0.8]",
        "['Great', 0.9]",
        "['Sick!', 1]",
        "['Perfect!!', 1]",
    )
    missing = [rank for rank in official_ranks if rank not in source]
    if missing:
        raise SystemExit(
            "Unofficial rating patch stopped: the source game's rating preset "
            "is missing entries: " + ", ".join(missing)
        )

    old_update_score = """\tpublic dynamic function updateScore(miss:Bool = false)
\t{
\t\tvar ret:Dynamic = callOnScripts('preUpdateScore', [miss], true);
\t\tif (ret == LuaUtils.Function_Stop)
\t\t\treturn;

\t\tvar str:String = ratingName;
\t\tif(totalPlayed != 0)
\t\t{
\t\t\tvar percent:Float = CoolUtil.floorDecimal(ratingPercent * 100, 2);
\t\t\tstr += ' (${percent}%) - ${ratingFC}';
\t\t}

\t\tvar tempScore:String = 'Score: ${songScore}'
\t\t+ (!instakillOnMiss ? ' | Misses: ${songMisses}' : "")
\t\t+ ' | Rating: ${str}';
\t\t// "tempScore" variable is used to prevent another memory leak, just in case
\t\t// "\\n" here prevents the text from being cut off by beat zooms
\t\tscoreTxt.text = '${tempScore}\\n';

\t\tif (!miss && !cpuControlled)
\t\t\tdoScoreBop();

\t\tcallOnScripts('onUpdateScore', [miss]);
\t}"""
    new_update_score = """\tpublic dynamic function updateScore(miss:Bool = false, scoreBop:Bool = true)
\t{
\t\tvar ret:Dynamic = callOnScripts('preUpdateScore', [miss], true);
\t\tif (ret == LuaUtils.Function_Stop)
\t\t\treturn;

\t\tcallOnScripts('onUpdateScore', [miss]);
\t}"""
    source = replace_once(
        source,
        old_update_score,
        new_update_score,
        "remove the generic Sick!/FC score text",
    )

    old_recalculate = """\tpublic function RecalculateRating(badHit:Bool = false) {
\t\tsetOnScripts('score', songScore);
\t\tsetOnScripts('misses', songMisses);
\t\tsetOnScripts('hits', songHits);
\t\tsetOnScripts('combo', combo);

\t\tvar ret:Dynamic = callOnScripts('onRecalculateRating', null, true);
\t\tif(ret != LuaUtils.Function_Stop)
\t\t{
\t\t\tratingName = '?';
\t\t\tif(totalPlayed != 0) //Prevent divide by 0
\t\t\t{
\t\t\t\t// Rating Percent
\t\t\t\tratingPercent = Math.min(1, Math.max(0, totalNotesHit / totalPlayed));
\t\t\t\t//trace((totalNotesHit / totalPlayed) + ', Total: ' + totalPlayed + ', notes hit: ' + totalNotesHit);

\t\t\t\t// Rating Name
\t\t\t\tratingName = ratingStuff[ratingStuff.length-1][0]; //Uses last string
\t\t\t\tif(ratingPercent < 1)
\t\t\t\t\tfor (i in 0...ratingStuff.length-1)
\t\t\t\t\t\tif(ratingPercent < ratingStuff[i][1])
\t\t\t\t\t\t{
\t\t\t\t\t\t\tratingName = ratingStuff[i][0];
\t\t\t\t\t\t\tbreak;
\t\t\t\t\t\t}
\t\t\t}
\t\t\tfullComboFunction();
\t\t}
\t\tupdateScore(badHit); // score will only update after rating is calculated, if it's a badHit, it shouldn't bounce
\t\tsetOnScripts('rating', ratingPercent);
\t\tsetOnScripts('ratingName', ratingName);
\t\tsetOnScripts('ratingFC', ratingFC);
\t}"""
    new_recalculate = """\tpublic function RecalculateRating(badHit:Bool = false, scoreBop:Bool = true) {
\t\tsetOnScripts('score', songScore);
\t\tsetOnScripts('misses', songMisses);
\t\tsetOnScripts('hits', songHits);
\t\tsetOnScripts('combo', combo);

\t\tif (totalPlayed > 0)
\t\t\tratingPercent = Math.max(0, Math.min(1, totalNotesHit / totalPlayed));

\t\tif (gf != null && combo > 0) {
\t\t\tvar anim:String = null;
\t\t\tif (combo % 200 == 0 && gf.animOffsets.exists('combo200')) anim = 'combo200';
\t\t\telse if (combo % 50 == 0 && gf.animOffsets.exists('combo50')) anim = 'combo50';
\t\t\tif (anim != null) {
\t\t\t\tgf.playAnim(anim, true);
\t\t\t\tgf.specialAnim = true;
\t\t\t}
\t\t}

\t\tsetOnScripts('rating', ratingPercent);
\t\tsetOnScripts('totalPlayed', totalPlayed);
\t\tsetOnScripts('totalNotesHit', totalNotesHit);
\t\tupdateScore(badHit, scoreBop);
\t}"""
    source = replace_once(
        source,
        old_recalculate,
        new_recalculate,
        "use the mod's percent-only rating calculation",
    )

    source = replace_once(
        source,
        "note.rating = daRating.name;\n\t\tscore = daRating.score;",
        """note.rating = daRating.name;
\t\tnote.comboBreak = daRating.comboBreak;
\t\tif (daRating.comboBreak && note.noteType != "emerald")
\t\t{
\t\t\tcombo = 0;
\t\t\ttotalPlayed++;
\t\t\tRecalculateRating(true);
\t\t}
\t\tscore = daRating.score;""",
        "apply the mod's bad/shit combo-break behavior",
    )

    # EXEUNOFFICIAL displays its own judgement image and number sprites, but
    # does not load or display Psych Engine's generic 'combo' word graphic.
    old_combo_sprite = """\t\tvar comboSpr:FlxSprite = new FlxSprite().loadGraphic(Paths.image(uiPrefix + 'combo' + uiSuffix));
\t\tcomboSpr.screenCenter();
\t\tcomboSpr.x = placement;
\t\tcomboSpr.acceleration.y = FlxG.random.int(200, 300) * playbackRate * playbackRate;
\t\tcomboSpr.velocity.y -= FlxG.random.int(140, 160) * playbackRate;
\t\tcomboSpr.visible = (!ClientPrefs.data.hideHud && showCombo);
\t\tcomboSpr.x += ClientPrefs.data.comboOffset[0];
\t\tcomboSpr.y -= ClientPrefs.data.comboOffset[1];
\t\tcomboSpr.antialiasing = antialias;
\t\tcomboSpr.y += 60;
\t\tcomboSpr.velocity.x += FlxG.random.int(1, 10) * playbackRate;
\t\tcomboGroup.add(rating);"""
    source = replace_once(
        source,
        old_combo_sprite,
        "\t\tcomboGroup.add(rating);",
        "remove the default combo-word sprite",
    )

    source = replace_once(
        source,
        "rating.setGraphicSize(Std.int(rating.width * 0.7));\n\t\t\tcomboSpr.setGraphicSize(Std.int(comboSpr.width * 0.7));",
        "rating.setGraphicSize(Std.int(rating.width * 0.66));",
        "use the mod's judgement popup sizing",
    )
    source = replace_once(
        source,
        "rating.setGraphicSize(Std.int(rating.width * daPixelZoom * 0.85));\n\t\t\tcomboSpr.setGraphicSize(Std.int(comboSpr.width * daPixelZoom * 0.85));",
        "rating.setGraphicSize(Std.int(rating.width * daPixelZoom * 4.4));",
        "use the mod's pixel judgement popup sizing",
    )
    source = replace_once(
        source,
        "comboSpr.updateHitbox();\n\t\trating.updateHitbox();",
        "rating.updateHitbox();",
        "remove combo-word hitbox handling",
    )

    old_digits = """\t\tvar seperatedScore:Array<Int> = [];

\t\tif(combo >= 1000) {
\t\t\tseperatedScore.push(Math.floor(combo / 1000) % 10);
\t\t}
\t\tseperatedScore.push(Math.floor(combo / 100) % 10);
\t\tseperatedScore.push(Math.floor(combo / 10) % 10);
\t\tseperatedScore.push(combo % 10);

\t\tvar daLoop:Int = 0;
\t\tvar xThing:Float = 0;
\t\tif (showCombo)
\t\t\tcomboGroup.add(comboSpr);"""
    new_digits = """\t\tvar seperatedScore:Array<Int> = [];
\t\tvar comboDigits:String = Std.string(combo);
\t\tif (comboDigits.length < 2) comboDigits = "0" + comboDigits;
\t\tfor (digitIndex in 0...comboDigits.length)
\t\t\tseperatedScore.push(cast Std.parseInt(comboDigits.charAt(digitIndex)));

\t\tvar daLoop:Int = 0;"""
    source = replace_once(
        source,
        old_digits,
        new_digits,
        "use the mod's two-digit-minimum combo counter",
    )
    source = replace_once(
        source,
        "\t\t\tif(numScore.x > xThing) xThing = numScore.x;\n",
        "",
        "remove positioning that depended on the combo-word sprite",
    )
    source = replace_once(
        source,
        "\t\tcomboSpr.x = xThing + 50;\n",
        "",
        "remove combo-word placement",
    )
    old_rating_tween = """\t\tFlxTween.tween(rating, {alpha: 0}, 0.2 / playbackRate, {
\t\t\tstartDelay: Conductor.crochet * 0.001 / playbackRate
\t\t});"""
    new_rating_tween = """\t\tFlxTween.tween(rating, {alpha: 0}, 0.2 / playbackRate, {
\t\t\tstartDelay: Conductor.crochet * 0.001 / playbackRate,
\t\t\tonComplete: function(tween:FlxTween)
\t\t\t{
\t\t\t\trating.destroy();
\t\t\t}
\t\t});"""
    source = replace_once(
        source,
        old_rating_tween,
        new_rating_tween,
        "destroy the official judgement popup after its fade",
    )
    old_combo_tween = """\t\tFlxTween.tween(comboSpr, {alpha: 0}, 0.2 / playbackRate, {
\t\t\tonComplete: function(tween:FlxTween)
\t\t\t{
\t\t\t\tcomboSpr.destroy();
\t\t\t\trating.destroy();
\t\t\t},
\t\t\tstartDelay: Conductor.crochet * 0.002 / playbackRate
\t\t});"""
    source = replace_once(
        source,
        old_combo_tween,
        "",
        "remove the unused combo-word popup and tween",
    )

    if "Paths.image(uiPrefix + 'combo' + uiSuffix)" in source:
        raise SystemExit("Unofficial rating patch stopped: default combo image lookup remains.")
    path.write_text(source, encoding="utf-8")
    print(f"Applied EXEUNOFFICIAL judgement and combo presentation to {path}")


def main() -> None:
    if len(sys.argv) != 4:
        raise SystemExit(
            "Usage: apply_unofficial_rating_preset.py Rating.hx Note.hx PlayState.hx"
        )
    patch_rating(Path(sys.argv[1]))
    patch_note(Path(sys.argv[2]))
    patch_play_state(Path(sys.argv[3]))


if __name__ == "__main__":
    main()
