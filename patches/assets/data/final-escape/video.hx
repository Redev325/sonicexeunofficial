// HTML5 browser video playback for Final Escape's original in-song clips.
// The gameplay remains active during these authored overlay scenes.
import objects.VideoSprite;

var sonicEXEFinalEscapeIntroVideo:VideoSprite = null;
var sonicEXEFinalEscapeDialogueVideo:VideoSprite = null;

function onSongStart():Void
{
    if (sonicEXEFinalEscapeIntroVideo != null)
        sonicEXEFinalEscapeIntroVideo.destroy();

    sonicEXEFinalEscapeIntroVideo = new VideoSprite();
    sonicEXEFinalEscapeIntroVideo.loadVideo(Paths.video("story-mode/fake intro"));
    sonicEXEFinalEscapeIntroVideo.playDelayed();
}

function onEvent(name:String, value1:String, value2:String):Void
{
    if (name != "finalescapeEvent")
        return;

    if (value1 == "wontgetaway" && Conductor.songPosition < 125000)
    {
        if (sonicEXEFinalEscapeDialogueVideo != null)
            sonicEXEFinalEscapeDialogueVideo.destroy();

        sonicEXEFinalEscapeDialogueVideo = new VideoSprite();
        sonicEXEFinalEscapeDialogueVideo.loadVideo(Paths.video("story-mode/you know"));
        sonicEXEFinalEscapeDialogueVideo.playDelayed();
    }
    else if (value1 == "wontgetaway2" && game.curBeat <= 409)
    {
        if (sonicEXEFinalEscapeDialogueVideo != null)
        {
            sonicEXEFinalEscapeDialogueVideo.destroy();
            sonicEXEFinalEscapeDialogueVideo = null;
        }
    }
}
