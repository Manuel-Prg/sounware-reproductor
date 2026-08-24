import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.components 3.0 as PlasmaComponents

Item {
    id: compactRoot
    property var player
    property var rootItem

    property string artUrlString: (player && player.artUrlString) ? player.artUrlString : ""

    implicitWidth: 36
    implicitHeight: 36

    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onClicked: {
            if (compactRoot.rootItem) {
                compactRoot.rootItem.expanded = !compactRoot.rootItem.expanded;
            }
        }

        PlasmaComponents.ToolTip.text: (player && player.trackTitle) ? (player.trackTitle + (player.artistName ? " - " + player.artistName : "")) : "Soundwave"
        PlasmaComponents.ToolTip.visible: containsMouse

        Item {
            anchors.fill: parent
            anchors.margins: 4

            Rectangle {
                anchors.fill: parent
                radius: 6
                color: "#22222a"
                clip: true

                Image {
                    anchors.fill: parent
                    source: compactRoot.artUrlString
                    fillMode: Image.PreserveAspectCrop
                    visible: status === Image.Ready
                }

                PlasmaComponents.ToolButton {
                    anchors.centerIn: parent
                    icon.name: "multimedia-audio-player"
                    display: PlasmaComponents.AbstractButton.IconOnly
                    visible: compactRoot.artUrlString === ""
                    onClicked: {
                        if (compactRoot.rootItem) {
                            compactRoot.rootItem.expanded = !compactRoot.rootItem.expanded;
                        }
                    }
                }
            }
        }
    }
}
