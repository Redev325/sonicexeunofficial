#!/usr/bin/env python3
"""Enable HTML5 cutscene playback with browser-native video elements.

The desktop Psych Engine video library is deliberately not linked for HTML5.
This patch adds a DOM video player and a small VideoSprite compatibility class
for mod HScript that uses the expanded fan-mod's VideoSprite API.
"""
from pathlib import Path
import sys


def replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"HTML5 video patch stopped: expected one {label} anchor, found {count}"
        )
    return source.replace(old, new)


WEB_VIDEO = r'''package cutscenes;

#if web
import js.Browser;
import js.html.Event;
import js.html.VideoElement;

/**
 * Full-screen HTML5 video player used for the fan-mod's MP4 cutscenes.
 * It sits above the OpenFL canvas, then removes itself and resumes gameplay
 * after the clip ends, fails to load, or the player skips it.
 */
class WebVideoCutscene
{
    public var element(default, null):VideoElement;
    public var completed(default, null):Bool = false;
    public var source(default, null):String;

    private static var activePlayer:WebVideoCutscene = null;
    private var completeCallbacks:Array<Void->Void> = [];
    private var endedHandler:Event->Void;
    private var errorHandler:Event->Void;
    private var clickHandler:Event->Void;
    private var keyHandler:Event->Void;

    public function new(source:String)
    {
        this.source = source;
        activePlayer = this;
        element = cast Browser.document.createElement("video");
        element.preload = "auto";
        element.autoplay = true;
        element.controls = false;
        element.loop = false;
        element.setAttribute("playsinline", "true");
        element.setAttribute("webkit-playsinline", "true");
        element.setAttribute("disablepictureinpicture", "true");
        element.src = source;

        element.style.setProperty("position", "fixed");
        element.style.setProperty("left", "0");
        element.style.setProperty("top", "0");
        element.style.setProperty("width", "100vw");
        element.style.setProperty("height", "100vh");
        element.style.setProperty("object-fit", "contain");
        element.style.setProperty("background", "#000");
        element.style.setProperty("z-index", "2147483647");
        element.style.setProperty("display", "block");
        element.style.setProperty("margin", "0");
        element.style.setProperty("padding", "0");

        endedHandler = function(_:Event):Void finish(true);
        errorHandler = function(_:Event):Void finish(true);
        clickHandler = function(_:Event):Void finish(true);
        keyHandler = function(event:Event):Void {
            var keyCode:Int = untyped event.keyCode;
            var key:String = untyped event.key;
            if (keyCode == 27 || keyCode == 13 || keyCode == 32 ||
                key == "Escape" || key == "Enter" || key == " ") {
                event.preventDefault();
                event.stopPropagation();
                untyped event.stopImmediatePropagation();
                finish(true);
            }
        };

        element.addEventListener("ended", endedHandler);
        element.addEventListener("error", errorHandler);
        element.addEventListener("click", clickHandler);
        Browser.document.addEventListener("keydown", keyHandler, true);
        Browser.document.body.appendChild(element);
    }

    public static function start(source:String, onComplete:Void->Void):WebVideoCutscene
    {
        if (activePlayer != null && !activePlayer.completed && activePlayer.source == source)
        {
            activePlayer.onComplete(onComplete);
            return activePlayer;
        }

        if (activePlayer != null && !activePlayer.completed)
            activePlayer.cancel();

        var player = new WebVideoCutscene(source);
        player.onComplete(onComplete);
        player.play();
        return player;
    }

    public function onComplete(callback:Void->Void):Void
    {
        if (callback != null && !completed)
            completeCallbacks.push(callback);
    }

    public function play():Void
    {
        if (completed || element == null) return;
        var playResult:Dynamic = element.play();
        if (playResult != null) {
            var rejected:Dynamic = function(_:Dynamic):Void {
                if (completed || element == null) return;
                // Browsers sometimes block the first unmuted play() call.
                // Retry muted so a cutscene cannot strand the game on a black
                // screen; normal user-gesture playback keeps the original audio.
                element.muted = true;
                var mutedResult:Dynamic = element.play();
                if (mutedResult != null) {
                    var mutedRejected:Dynamic = function(_:Dynamic):Void finish(true);
                    Reflect.callMethod(mutedResult, Reflect.field(mutedResult, "catch"), [mutedRejected]);
                }
            };
            Reflect.callMethod(playResult, Reflect.field(playResult, "catch"), [rejected]);
        }
    }

    public function pause():Void
    {
        if (!completed && element != null) element.pause();
    }

    public function resume():Void
    {
        play();
    }

    public function isPlaying():Bool
    {
        return !completed && element != null && !element.paused;
    }

    public function setCurrentTime(seconds:Float):Void
    {
        if (!completed && element != null) element.currentTime = Math.max(0, seconds);
    }

    public function getCurrentTime():Float
    {
        return (!completed && element != null) ? element.currentTime : 0;
    }

    public function stop():Void
    {
        finish(true);
    }

    public function cancel():Void
    {
        finish(false);
    }

    public function destroy():Void
    {
        cancel();
    }

    private function finish(notify:Bool):Void
    {
        if (completed) return;
        completed = true;
        if (activePlayer == this) activePlayer = null;

        if (element != null) {
            element.pause();
            element.removeEventListener("ended", endedHandler);
            element.removeEventListener("error", errorHandler);
            element.removeEventListener("click", clickHandler);
            Browser.document.removeEventListener("keydown", keyHandler, true);
            if (element.parentNode != null) element.parentNode.removeChild(element);
            element.src = "";
            element = null;
        }

        var callbacks = completeCallbacks.copy();
        completeCallbacks = [];
        if (notify)
            for (callback in callbacks) if (callback != null) callback();
    }
}
#end
'''

VIDEO_SPRITE = r'''package objects;

#if web
import flixel.FlxCamera;
import flixel.group.FlxSpriteGroup;
import backend.Conductor;
import flixel.util.FlxTimer;
import cutscenes.WebVideoCutscene;

/**
 * HTML5 compatibility implementation for the custom fan-mod VideoSprite.
 * It keeps the API used by stage HScript while rendering the clip through a
 * browser video element above the game canvas.
 */
class VideoSprite extends FlxSpriteGroup
{
    public var camera:FlxCamera;
    public var autoDestroyOnComplete:Bool = true;
    public var canSkip:Bool = true;
    public var skipNeed:Float = 1.5;
    public var skipHold:Float = 0;
    public var onSkip:Void->Void = null;
    public var initialConductTime:Float = 0;
    public var isStateAffected:Bool = true;
    public var videoPath(default, null):String = null;

    private var player:WebVideoCutscene = null;
    private var completeCallbacks:Array<Void->Void> = [];

    public function new(x:Float = 0, y:Float = 0, autoDestroy:Bool = true)
    {
        super(x, y);
        autoDestroyOnComplete = autoDestroy;
    }

    public function loadVideo(path:String, ?args:Array<String>):Bool
    {
        if (path == null || path.length == 0) return false;
        videoPath = path;
        return true;
    }

    public function precacheVideo(path:String, ?args:Array<String>):Bool
    {
        if (path == null || path.length == 0) return false;
        videoPath = path;
        return true;
    }

    public function playDelayed(delay:Float = 0):Void
    {
        if (delay <= 0) {
            play();
        } else {
            new FlxTimer().start(delay, function(_:FlxTimer):Void play());
        }
    }

    public function play():Void
    {
        if (videoPath == null || videoPath.length == 0) return;
        if (player != null && player.isPlaying() && player.source == videoPath)
            return;
        if (player != null) player.cancel();

        initialConductTime = Conductor.songPosition;
        player = WebVideoCutscene.start(videoPath, function():Void {
            player = null;
            var callbacks = completeCallbacks.copy();
            completeCallbacks = [];
            for (callback in callbacks) if (callback != null) callback();
            if (autoDestroyOnComplete) destroy();
        });
    }

    public function pause():Void
    {
        if (player != null) player.pause();
    }

    public function resume():Void
    {
        if (player != null) player.resume();
    }

    public function stop():Void
    {
        var current = player;
        player = null;
        if (current != null) current.cancel();
    }

    public function isPlaying():Bool
    {
        return player != null && player.isPlaying();
    }

    public function onComplete(callback:Void->Void):VideoSprite
    {
        if (callback != null) completeCallbacks.push(callback);
        return this;
    }

    public function onStart(callback:Void->Void):VideoSprite
    {
        if (callback != null) callback();
        return this;
    }

    public function onFormat(callback:Void->Void):VideoSprite
    {
        if (callback != null) callback();
        return this;
    }

    public function onEnd(callback:Void->Void, once:Bool = false, priority:Int = 0):Void
    {
        onComplete(callback);
    }

    public function onStartEvent(callback:Void->Void, once:Bool = false, priority:Int = 0):Void
    {
        onStart(callback);
    }

    public function onFormatEvent(callback:Void->Void, once:Bool = false, priority:Int = 0):Void
    {
        onFormat(callback);
    }

    public function setTime(milliseconds:Float):Void
    {
        if (player != null) player.setCurrentTime(milliseconds / 1000);
    }

    public function getTime():Float
    {
        return player != null ? player.getCurrentTime() * 1000 : 0;
    }

    public function setVideoPercent(percent:Float):Void
    {
        // Browsers report duration only after metadata has loaded. Keep this
        // compatibility no-op safe for scripts that use the native API.
    }

    public function getVideoPercent():Float
    {
        return 0;
    }

    public function seekToMs(milliseconds:Float):Void
    {
        setTime(milliseconds);
    }

    public function seekToSeconds(seconds:Float):Void
    {
        if (player != null) player.setCurrentTime(seconds);
    }

    override public function setGraphicSize(width:Float = 0, height:Float = 0):Void
    {
        // The DOM video element is already sized to the viewport.
    }

    override public function destroy():Void
    {
        stop();
        completeCallbacks = [];
        super.destroy();
    }
}
#end
'''


def main() -> None:
    if len(sys.argv) != 5:
        raise SystemExit(
            "Usage: apply_html5_video_support.py PlayState.hx WebVideoCutscene.hx VideoSprite.hx Paths.hx"
        )

    play_state_path = Path(sys.argv[1])
    web_video_path = Path(sys.argv[2])
    video_sprite_path = Path(sys.argv[3])
    paths_path = Path(sys.argv[4])

    source = play_state_path.read_text(encoding="utf-8")
    source = replace_once(
        source,
        "import cutscenes.DialogueBoxPsych;",
        "import cutscenes.DialogueBoxPsych;\n#if web\nimport cutscenes.WebVideoCutscene;\n#end",
        "WebVideoCutscene import",
    )

    # Expose the compatibility objects referenced by the fan-mod's HScript.
    source = replace_once(
        source,
        "\tpublic var inCutscene:Bool = false;",
        "\tpublic var inCutscene:Bool = false;\n#if web\n\tpublic var videoCutscene:objects.VideoSprite = null;\n#end",
        "videoCutscene field",
    )
    source = replace_once(
        source,
        "\tpublic var camOther:FlxCamera;",
        "\tpublic var camOther:FlxCamera;\n#if web\n\tpublic var camVideo(get, never):FlxCamera;\n\tinline function get_camVideo():FlxCamera return camOther;\n#end",
        "camVideo compatibility alias",
    )

    start_marker = "\tpublic function startVideo(name:String)\n\t{"
    end_marker = "\n\tfunction startAndEnd()"
    if source.count(start_marker) != 1 or source.count(end_marker) != 1:
        raise SystemExit("HTML5 video patch stopped: PlayState.startVideo anchors were not unique.")

    begin = source.index(start_marker)
    finish = source.index(end_marker, begin)
    original_method = source[begin:finish]
    open_brace = original_method.index("{")
    close_brace = original_method.rfind("}")
    if close_brace <= open_brace:
        raise SystemExit("HTML5 video patch stopped: malformed PlayState.startVideo method.")

    native_body = original_method[open_brace + 1:close_brace]
    replacement = """\tpublic function startVideo(name:String)
\t{
#if web
\t\tinCutscene = true;
\t\tif (videoCutscene != null) videoCutscene.destroy();
\t\tvideoCutscene = new objects.VideoSprite(0, 0, false);
\t\tvideoCutscene.onComplete(function():Void {
\t\t\tvar finishedVideo = videoCutscene;
\t\t\tvideoCutscene = null;
\t\t\tif (finishedVideo != null) finishedVideo.destroy();
\t\t\tif (FlxG.state == this) startAndEnd();
\t\t});
\t\tif (!videoCutscene.loadVideo(Paths.video(name))) {
\t\t\tvideoCutscene.destroy();
\t\t\tvideoCutscene = null;
\t\t\tstartAndEnd();
\t\t\treturn;
\t\t}
\t\tvideoCutscene.playDelayed();
#else
""" + native_body + """#end
\t}
"""
    source = source[:begin] + replacement + source[finish:]
    play_state_path.write_text(source, encoding="utf-8")

    web_video_path.parent.mkdir(parents=True, exist_ok=True)
    web_video_path.write_text(WEB_VIDEO, encoding="utf-8")
    video_sprite_path.parent.mkdir(parents=True, exist_ok=True)
    video_sprite_path.write_text(VIDEO_SPRITE, encoding="utf-8")

    paths_source = paths_path.read_text(encoding="utf-8")
    paths_source = replace_once(
        paths_source,
        "\tstatic public function video(key:String)\n\t{",
        "\tstatic public function video(key:String)\n\t{\n#if web\n\t\tvar currentPack:String = Mods.currentModDirectory;\n\t\tif (currentPack != null && currentPack.length > 0) {\n\t\t\tvar packKey:String = currentPack.toLowerCase().split(' ').join('-');\n\t\t\tvar packPath:String = 'assets/videos/' + packKey + '/' + key + '.$VIDEO_EXT';\n\t\t\tif (OpenFlAssets.exists(packPath, AssetType.BINARY)) return packPath;\n\t\t}\n\t\treturn 'assets/videos/$key.$VIDEO_EXT';\n#else",
        "Paths.video browser resolver start",
    )
    method_start = paths_source.index("\tstatic public function video(key:String)\n\t{")
    method_end = paths_source.index("\n\t}", method_start)
    method = paths_source[method_start:method_end] + "\n#endif"
    paths_source = paths_source[:method_start] + method + paths_source[method_end:]
    paths_source = replace_once(
        paths_source,
        "#if MODS_ALLOWED\nimport backend.Mods;\n#end",
        "#if (MODS_ALLOWED || web)\nimport backend.Mods;\n#end",
        "Paths Mods import guard",
    )
    paths_path.write_text(paths_source, encoding="utf-8")

    print("Enabled browser-native MP4 playback, pack-aware video paths, and the fan-mod VideoSprite compatibility API.")


if __name__ == "__main__":
    main()
