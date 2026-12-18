// HTML5 port of the original You Can't Run opening and Triple Trouble ending clips.
var sonicEXEYCRIntroVideoStarted:Bool = false;
var sonicEXYCREndVideoStarted:Bool = false;

function onCreate():Void
{
    if (!sonicEXEYCRIntroVideoStarted)
    {
        game.camGame.visible = false;
        game.camHUD.visible = false;
    }
}

function onStartCountdown():Dynamic
{
    if (!sonicEXEYCRIntroVideoStarted)
    {
        sonicEXEYCRIntroVideoStarted = true;
        game.startVideo("story-mode/YRC");
        return Function_Stop;
    }

    game.camGame.visible = true;
    game.camHUD.visible = true;
    return Function_Continue;
}

function onEndSong():Dynamic
{
    if (!sonicEXYCREndVideoStarted)
    {
        sonicEXYCREndVideoStarted = true;
        game.camGame.visible = false;
        game.camHUD.visible = false;
        game.camOther.visible = false;
        game.startVideo("story-mode/tripletrouble");
        return Function_Stop;
    }

    return Function_Continue;
}
