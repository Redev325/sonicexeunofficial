// HTML5 port of the original Too Slow pre-song cutscene hook.
var sonicEXETooSlowVideoStarted:Bool = false;

function onStartCountdown():Dynamic
{
    if (!sonicEXETooSlowVideoStarted)
    {
        sonicEXETooSlowVideoStarted = true;
        game.startVideo("story-mode/tooslow");
        return Function_Stop;
    }
    return Function_Continue;
}
