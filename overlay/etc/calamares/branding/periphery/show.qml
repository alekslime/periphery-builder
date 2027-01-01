import QtQuick 2.0

// Shown while the system is being copied to the disk.
Item {
    id: root
    clip: true

    property int slideIndex: 0
    property var slides: [
        { "title": "Made for learning", "text": "The system stays out of the way. What you make here is yours." },
        { "title": "AI is blocked", "text": "Chatbots, code assistants and AI answers are kept out from the first start. It's your computer, so you can change that in Focus." },
        { "title": "Tools for your subject", "text": "After the restart, tell Welcome what you study and it installs what you need." },
        { "title": "When you get stuck", "text": "I'm Stuck gives you one hint at a time. Library has the books, courses and exercises." }
    ]

    function onActivate() { slideIndex = 0; advance.restart(); }
    function onLeave() { advance.stop(); }

    Image {
        anchors.fill: parent
        source: "file:///usr/share/backgrounds/periphery/desert-dusk.jpg"
        sourceSize.width: 1600
        fillMode: Image.PreserveAspectCrop
    }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#3014201B" }
            GradientStop { position: 1.0; color: "#F014201B" }
        }
    }
    Column {
        id: content
        anchors { left: parent.left; right: parent.right; bottom: dots.top; margins: 36; bottomMargin: 24 }
        spacing: 8
        Text {
            width: parent.width
            text: root.slides[root.slideIndex].title
            color: "#F1EEE4"
            font { family: "Ubuntu Sans"; pixelSize: 30; bold: true }
        }
        Text {
            width: Math.min(parent.width, 560)
            text: root.slides[root.slideIndex].text
            color: "#DDE2DA"
            font { family: "Ubuntu Sans"; pixelSize: 16 }
            lineHeight: 1.25
            wrapMode: Text.WordWrap
        }
    }
    Row {
        id: dots
        anchors { left: parent.left; bottom: parent.bottom; leftMargin: 36; bottomMargin: 28 }
        spacing: 8
        Repeater {
            model: root.slides.length
            Rectangle {
                width: index === root.slideIndex ? 24 : 8
                height: 8
                radius: 4
                color: index === root.slideIndex ? "#C8B08A" : "#80F1EEE4"
                Behavior on width { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
            }
        }
    }
    Timer { id: advance; interval: 8000; repeat: true; running: true; onTriggered: change.start() }
    SequentialAnimation {
        id: change
        NumberAnimation { target: content; property: "opacity"; to: 0; duration: 300; easing.type: Easing.InCubic }
        ScriptAction { script: root.slideIndex = (root.slideIndex + 1) % root.slides.length }
        NumberAnimation { target: content; property: "opacity"; to: 1; duration: 300; easing.type: Easing.OutCubic }
    }
}
