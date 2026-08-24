import QtQuick
import QtQuick.Controls 2.15
import QtQuick.Layouts
import org.kde.plasma.components 3.0 as PlasmaComponents
import org.kde.plasma.private.mpris as Mpris

Item {
    id: fullRoot
    property var player

    implicitWidth: 320
    implicitHeight: 380
    Layout.preferredWidth: 320
    Layout.preferredHeight: 380
    Layout.minimumWidth: 320
    Layout.minimumHeight: 380

    property string trackTitle: (player && player.trackTitle) ? player.trackTitle : ""
    property string artistName: (player && player.artistName) ? player.artistName : ""
    property string albumName: (player && player.albumName) ? player.albumName : ""
    property string artUrlString: (player && player.artUrlString) ? player.artUrlString : ""
    property bool isPlaying: player ? (player.playbackStatus === Mpris.PlaybackStatus.Playing || player.playbackStatus === 1) : false
    property bool isShuffle: (player && player.container && player.container.Shuffle !== undefined) ? player.container.Shuffle : false
    property string loopStatus: (player && player.container && player.container.LoopStatus !== undefined) ? player.container.LoopStatus : "None"

    property double currentPosition: 0

    function clampPosition(pos, len) {
        if (!pos || isNaN(pos) || pos < 0) return 0;
        if (len > 0 && pos > len) return len;
        return pos;
    }

    function formatTime(us) {
        if (!us || us <= 0) return "0:00";
        var totalSec = Math.floor(us / 1000000);
        var m = Math.floor(totalSec / 60);
        var s = totalSec % 60;
        return m + ":" + (s < 10 ? "0" : "") + s;
    }

    function triggerPlayPause() {
        if (!player || !player.container) return;
        if (typeof player.container.PlayPause === "function") player.container.PlayPause();
    }

    function triggerPrevious() {
        if (!player || !player.container) return;
        if (typeof player.container.Previous === "function") player.container.Previous();
    }

    function triggerNext() {
        if (!player || !player.container) return;
        if (typeof player.container.Next === "function") player.container.Next();
    }

    function triggerRaise() {
        if (!player || !player.container) return;
        if (typeof player.container.Raise === "function") player.container.Raise();
    }

    function triggerShuffle() {
        if (!player || !player.container) return;
        if ("Shuffle" in player.container) {
            player.container.Shuffle = !player.container.Shuffle;
        }
    }

    function triggerRepeat() {
        if (!player || !player.container) return;
        if ("LoopStatus" in player.container) {
            var current = player.container.LoopStatus || "None";
            if (current === "None") {
                player.container.LoopStatus = "Playlist";
            } else if (current === "Playlist") {
                player.container.LoopStatus = "Track";
            } else {
                player.container.LoopStatus = "None";
            }
        }
    }

    // Timer to smoothly advance progress every second while playing
    Timer {
        id: positionTimer
        interval: 1000
        running: fullRoot.isPlaying
        repeat: true
        onTriggered: {
            if (fullRoot.player && fullRoot.player.length > 0) {
                fullRoot.currentPosition = fullRoot.clampPosition(fullRoot.currentPosition + 1000000, fullRoot.player.length);
            }
        }
    }

    onPlayerChanged: {
        if (player) {
            fullRoot.currentPosition = fullRoot.clampPosition(player.position, player.length);
        } else {
            fullRoot.currentPosition = 0;
        }
    }

    Connections {
        target: fullRoot.player
        ignoreUnknownSignals: true
        function onPositionChanged() {
            if (fullRoot.player) {
                fullRoot.currentPosition = fullRoot.clampPosition(fullRoot.player.position, fullRoot.player.length);
            }
        }
    }

    // Glassmorphism Card Container
    Rectangle {
        id: bgCard
        anchors.fill: parent
        color: "#16161c"
        opacity: 0.88
        radius: 16
        border.color: Qt.rgba(1, 1, 1, 0.12)
        border.width: 1

        // Background Artwork Layer
        Image {
            id: bgArt
            anchors.fill: parent
            source: fullRoot.artUrlString
            fillMode: Image.PreserveAspectCrop
            opacity: 0.15
            visible: source !== ""
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 8

        // Top Section: Cover Art (Clickable to Raise App)
        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 130
            Layout.alignment: Qt.AlignHCenter

            Rectangle {
                id: coverCard
                width: 130
                height: 130
                anchors.centerIn: parent
                radius: 12
                color: "#22222a"
                clip: true

                Image {
                    anchors.fill: parent
                    source: fullRoot.artUrlString
                    fillMode: Image.PreserveAspectCrop
                    visible: status === Image.Ready
                }

                PlasmaComponents.Label {
                    anchors.centerIn: parent
                    text: "🎵"
                    font.pixelSize: 42
                    visible: fullRoot.artUrlString === ""
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: fullRoot.triggerRaise()
                }
            }
        }

        // Song Title & Artist Info
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 2

            PlasmaComponents.Label {
                Layout.fillWidth: true
                text: fullRoot.trackTitle !== "" ? fullRoot.trackTitle : "Soundwave"
                font.bold: true
                font.pixelSize: 14
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
            }

            PlasmaComponents.Label {
                Layout.fillWidth: true
                text: fullRoot.artistName !== "" ? (fullRoot.artistName + (fullRoot.albumName !== "" ? " · " + fullRoot.albumName : "")) : "Sin reproducción"
                font.pixelSize: 11
                opacity: 0.7
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
            }
        }

        // Timeline Progress Slider
        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            PlasmaComponents.Label {
                text: fullRoot.formatTime(fullRoot.currentPosition)
                font.pixelSize: 10
                opacity: 0.65
            }

            PlasmaComponents.Slider {
                id: progressSlider
                Layout.fillWidth: true
                from: 0
                to: (fullRoot.player && fullRoot.player.length > 0) ? fullRoot.player.length : 100
                value: fullRoot.clampPosition(fullRoot.currentPosition, (fullRoot.player ? fullRoot.player.length : 100))
                enabled: fullRoot.player && fullRoot.player.canSeek

                onMoved: {
                    fullRoot.currentPosition = value;
                    if (fullRoot.player && fullRoot.player.container && typeof fullRoot.player.container.SetPosition === "function") {
                        fullRoot.player.container.SetPosition(value);
                    }
                }
            }

            PlasmaComponents.Label {
                text: fullRoot.formatTime(fullRoot.player ? fullRoot.player.length : 0)
                font.pixelSize: 10
                opacity: 0.65
            }
        }

        // Media Action Controls Row
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 12

            PlasmaComponents.ToolButton {
                icon.name: "media-playlist-shuffle"
                opacity: fullRoot.isShuffle ? 1.0 : 0.4
                onClicked: fullRoot.triggerShuffle()
                PlasmaComponents.ToolTip.text: fullRoot.isShuffle ? "Aleatorio activado" : "Aleatorio desactivado"
                PlasmaComponents.ToolTip.visible: hovered
            }

            PlasmaComponents.ToolButton {
                icon.name: "media-skip-backward"
                enabled: fullRoot.player ? fullRoot.player.canGoPrevious : true
                onClicked: fullRoot.triggerPrevious()
            }

            // Play / Pause Accent Button
            Rectangle {
                width: 40
                height: 40
                radius: 20
                color: "#1DB954"

                PlasmaComponents.ToolButton {
                    anchors.centerIn: parent
                    icon.name: fullRoot.isPlaying ? "media-playback-pause" : "media-playback-start"
                    onClicked: fullRoot.triggerPlayPause()
                }
            }

            PlasmaComponents.ToolButton {
                icon.name: "media-skip-forward"
                enabled: fullRoot.player ? fullRoot.player.canGoNext : true
                onClicked: fullRoot.triggerNext()
            }

            PlasmaComponents.ToolButton {
                icon.name: fullRoot.loopStatus === "Track" ? "media-playlist-repeat-song" : "media-playlist-repeat"
                opacity: fullRoot.loopStatus !== "None" ? 1.0 : 0.4
                onClicked: fullRoot.triggerRepeat()
                PlasmaComponents.ToolTip.text: fullRoot.loopStatus === "Track" ? "Repetir una canción" : (fullRoot.loopStatus === "Playlist" ? "Repetir lista" : "Repetición desactivada")
                PlasmaComponents.ToolTip.visible: hovered
            }
        }

        // Volume Row
        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            PlasmaComponents.ToolButton {
                icon.name: (fullRoot.player && fullRoot.player.volume === 0) ? "audio-volume-muted" : "audio-volume-high"
                display: PlasmaComponents.AbstractButton.IconOnly
            }

            PlasmaComponents.Slider {
                id: volumeSlider
                Layout.fillWidth: true
                from: 0.0
                to: 1.0
                value: fullRoot.player ? fullRoot.player.volume : 1.0
                onMoved: {
                    if (fullRoot.player && typeof fullRoot.player.setVolume === "function") {
                        fullRoot.player.setVolume(value);
                    }
                }
            }

            PlasmaComponents.Label {
                text: Math.round(volumeSlider.value * 100) + "%"
                font.pixelSize: 10
                opacity: 0.7
            }
        }
    }
}
