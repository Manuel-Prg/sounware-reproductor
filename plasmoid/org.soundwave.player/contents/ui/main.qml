import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components 3.0 as PlasmaComponents
import org.kde.plasma.private.mpris as Mpris

PlasmoidItem {
    id: root

    width: 320
    height: 380

    Instantiator {
        id: playerInstantiator
        model: Mpris.MultiplexerModel {}
        delegate: Item {
            property string trackTitle: model.track || ""
            property string artistName: model.artist || ""
            property string albumName: model.album || ""
            property string artUrlString: model.artUrl || ""
            property int playbackStatus: model.playbackStatus || 0
            property double position: model.position || 0
            property double length: model.length || 0
            property double volume: model.volume !== undefined ? model.volume : 1.0
            property bool canControl: model.canControl !== undefined ? model.canControl : true
            property bool canGoNext: model.canGoNext !== undefined ? model.canGoNext : true
            property bool canGoPrevious: model.canGoPrevious !== undefined ? model.canGoPrevious : true
            property bool canSeek: model.canSeek !== undefined ? model.canSeek : true
            property var container: model.container

            function setVolume(v) {
                model.volume = v;
                if (model.container) {
                    if ("volume" in model.container) model.container.volume = v;
                    if ("Volume" in model.container) model.container.Volume = v;
                }
            }
        }
    }

    property var currentPlayer: playerInstantiator.object

    compactRepresentation: CompactView {
        player: root.currentPlayer
        rootItem: root
    }

    fullRepresentation: FullView {
        player: root.currentPlayer
    }
}
