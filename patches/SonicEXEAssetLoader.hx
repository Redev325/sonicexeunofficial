package backend;

import haxe.io.Path;
import lime.app.Future;
import lime.app.Promise;
import lime.utils.AssetLibrary;
import lime.utils.AssetManifest;
import lime.utils.Assets as LimeAssets;

/**
 * Registers an asset library from its manifest without downloading every file.
 * Assets are fetched only when the selected song or stage actually requests them.
 */
class SonicEXEAssetLoader
{
    private static var pending:Map<String, Future<AssetLibrary>> = new Map();

    public static function loadLibraryManifest(id:String):Future<AssetLibrary>
    {
        var loaded = LimeAssets.getLibrary(id);
        if (loaded != null)
            return Future.withValue(loaded);

        if (pending.exists(id))
            return pending.get(id);

        var promise = new Promise<AssetLibrary>();
        pending.set(id, promise.future);

        var path = id;
        var rootPath = null;

        @:privateAccess
        var libraryPaths = LimeAssets.libraryPaths;
        if (libraryPaths.exists(id))
        {
            path = libraryPaths[id];
            rootPath = Path.directory(path);
        }
        else
        {
            if (StringTools.endsWith(path, ".bundle"))
            {
                rootPath = path;
                path += "/library.json";
            }
            else
            {
                rootPath = Path.directory(path);
            }

            @:privateAccess
            path = LimeAssets.__cacheBreak(path);
        }

        AssetManifest.loadFromFile(path, rootPath).onComplete(function(manifest)
        {
            if (manifest == null)
            {
                pending.remove(id);
                promise.error("Cannot parse asset manifest for library \"" + id + "\"");
                return;
            }

            var library = AssetLibrary.fromManifest(manifest);
            if (library == null)
            {
                pending.remove(id);
                promise.error("Cannot open library \"" + id + "\"");
                return;
            }

            @:privateAccess
            LimeAssets.libraries.set(id, library);
            library.onChange.add(LimeAssets.onChange.dispatch);
            pending.remove(id);
            promise.completeWith(Future.withValue(library));
        }).onError(function(error)
        {
            pending.remove(id);
            promise.error("There is no asset library with an ID of \"" + id + "\": " + Std.string(error));
        });

        return promise.future;
    }
}
