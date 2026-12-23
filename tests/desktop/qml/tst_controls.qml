pragma ComponentBehavior: Bound
import QtQuick
import QtTest
import Recitara.Ui

// The controls under the hands of somebody who uses the mouse, and of somebody who does not.
Item {
    id: root

    width: 500
    height: 600

    readonly property var voices: [
        {
            value: "a",
            text: "Anna"
        },
        {
            value: "b",
            text: "Bella",
            disabled: true
        },
        {
            value: "c",
            text: "Clara"
        }
    ]

    Component {
        id: choice

        Choice {
            width: 400
            label: "Voice"
            options: root.voices
            value: "a"
        }
    }

    Component {
        id: select

        Select {
            width: 200
            label: "Voice"
            options: root.voices
            value: "a"
        }
    }

    Component {
        id: button

        Button {
            text: "Record"
        }
    }

    // Two icons in frames that cut off what is outside: one stands in its frame, one below it.
    Component {
        id: framed

        Row {
            Repeater {
                model: [0, 60]

                Item {
                    id: frame

                    required property int modelData

                    width: 40
                    height: 100

                    Item {
                        width: 40
                        height: 40
                        clip: true

                        Icon {
                            y: frame.modelData
                            size: 40
                            thickness: 12
                            name: "check"
                            color: "#ff0000"
                        }
                    }
                }
            }
        }
    }

    Component {
        id: field

        TextField {
            width: 200
            label: "Name"
        }
    }

    Component {
        id: answered

        TextField {
            id: name

            // Like a page that hears about something else all the time, and refuses "No".
            property var page: ({
                    name: "Later"
                })

            width: 200
            label: "Name"
            onSettled: text => {
                if (text !== "No")
                    name.page = {
                        name: text.trim()
                    };
            }

            FieldValue {
                into: name
                value: name.page.name
            }
        }
    }

    Component {
        id: search

        SearchField {
            width: 200
            label: "Find"
        }
    }

    Component {
        id: toggle

        Switch {
            width: 200
            label: "Rain"
        }
    }

    Component {
        id: slider

        Slider {
            width: 200
            label: "How loud"
            value: 0.5
            step: 0.1
        }
    }

    Component {
        id: dialog

        ConfirmDialog {
            title: "Stop?"
            yes: "Stop it"
        }
    }

    Component {
        id: page

        Scroll {
            id: scroll

            width: 300
            height: 200

            Column {
                width: scroll.width

                Repeater {
                    model: 10

                    Button {
                        required property int index

                        text: "Row " + index
                    }
                }
            }
        }
    }

    Component {
        id: list

        Column {
            width: 300

            Repeater {
                model: 3

                ListRow {
                    required property int index

                    width: 300
                    label: "Row " + index

                    Words {
                        text: "Row"
                    }
                }
            }
        }
    }

    SignalSpy {
        id: spy
    }

    TestCase {
        name: "Controls"
        when: windowShown

        function made(component: Component): Item {
            return createTemporaryObject(component, root) as Item;
        }

        function listen(target: QtObject, name: string) {
            spy.target = null;
            spy.signalName = name;
            spy.target = target;
            spy.clear();
        }

        // The lowest point of the tick is at 9, 17 of 24.
        function test_an_icon_that_is_scrolled_out_of_its_frame_is_not_drawn() {
            made(framed);
            const picture = grabImage(root);
            const at = Qt.point(9 / 24 * 40, 17 / 24 * 40 - 1);
            compare(picture.pixel(at.x, at.y).toString(), "#ff0000");
            verify(picture.pixel(40 + at.x, 60 + at.y).toString() !== "#ff0000");
        }

        function test_arrows_move_a_choice_and_skip_what_is_not_possible() {
            const item = made(choice);
            listen(item, "picked");
            item.children[2].children[0].forceActiveFocus();
            keyClick(Qt.Key_Right);
            compare(spy.signalArguments[0][0], "c");
        }

        function test_a_choice_shows_what_the_page_says_not_what_was_clicked() {
            const item = made(choice);
            const clara = item.children[2].children[2];
            listen(item, "picked");
            mouseClick(clara);
            compare(spy.count, 1);
            compare(clara.checked, false);
            item.value = "c";
            compare(clara.checked, true);
        }

        function test_a_select_opens_with_the_keyboard_and_tells_what_was_picked() {
            const item = made(select);
            listen(item, "picked");
            item.forceActiveFocus();
            keyClick(Qt.Key_Space);
            tryCompare(item.box.popup, "opened", true);
            keyClick(Qt.Key_Down);
            keyClick(Qt.Key_Down);
            keyClick(Qt.Key_Return);
            compare(spy.signalArguments[0][0], "c");
            compare(item.box.displayText, "Anna");
        }

        function test_the_wheel_never_changes_a_select() {
            const item = made(select);
            // The neighbour has to be one that could be picked, or this would prove nothing.
            item.options = root.voices.filter(voice => voice.disabled !== true);
            listen(item, "picked");
            mouseWheel(item, 100, 40, 0, -120);
            compare(spy.count, 0);
        }

        function test_a_busy_button_cannot_be_pressed_twice() {
            const item = made(button);
            listen(item, "clicked");
            mouseClick(item);
            item.busy = true;
            mouseClick(item);
            compare(spy.count, 1);
        }

        function test_a_field_tells_what_somebody_types_but_not_what_the_page_sets() {
            const item = made(field);
            listen(item, "edited");
            item.text = "Emma";
            compare(spy.count, 0);
            item.forceActiveFocus();
            keyClick(Qt.Key_End);
            keyClick("s");
            compare(spy.signalArguments[0][0], "Emmas");
        }

        function test_escape_empties_a_search_and_then_belongs_to_others() {
            const item = made(search);
            item.forceActiveFocus();
            keyClick("x");
            listen(item, "edited");
            keyClick(Qt.Key_Escape);
            compare(item.text, "");
            compare(spy.signalArguments[0][0], "");
            keyClick(Qt.Key_Escape);
            compare(spy.count, 1);
        }

        function test_a_switch_asks_and_waits_for_the_page_to_agree() {
            const item = made(toggle);
            listen(item, "toggled");
            item.forceActiveFocus();
            keyClick(Qt.Key_Space);
            compare(spy.signalArguments[0][0], true);
            const shown = item.children[0].children[0];
            compare(shown.checked, false);
            item.on = true;
            compare(shown.checked, true);
        }

        function test_a_slider_settles_once_the_key_is_let_go() {
            const item = made(slider);
            listen(item, "settled");
            item.children[1].forceActiveFocus();
            keyPress(Qt.Key_Right);
            compare(spy.count, 0);
            keyRelease(Qt.Key_Right);
            compare(spy.count, 1);
            fuzzyCompare(spy.signalArguments[0][0], 0.6, 0.001);
        }

        function test_a_dialog_keeps_the_keyboard_and_escape_closes_it() {
            const box = createTemporaryObject(dialog, root);
            box.open();
            tryCompare(box, "opened", true);
            for (let i = 0; i < 6; ++i) {
                keyClick(Qt.Key_Tab);
                let inside = false;
                for (let at = root.Window.activeFocusItem; at; at = at.parent)
                    inside = inside || at === box.contentItem;
                verify(inside, "after " + (i + 1) + " times Tab");
            }
            keyClick(Qt.Key_Escape);
            tryCompare(box, "visible", false);
        }

        function test_what_is_being_typed_is_not_written_over() {
            const item = made(answered);
            compare(item.text, "Later");
            item.editor.forceActiveFocus();
            item.editor.selectAll();
            keyClick("D");
            // The same name, but the page has something new to say about somebody else.
            item.page = {
                name: "Later",
                lines: 12
            };
            keyClick("u");
            compare(item.text, "Du");
            keyClick(Qt.Key_Space);
            keyClick(Qt.Key_Return);
            tryCompare(item, "text", "Du");
            item.page = {
                name: "Duchess"
            };
            compare(item.text, "Duchess");
        }

        function test_a_field_shows_what_the_page_says_after_a_refusal() {
            const item = made(answered);
            item.editor.forceActiveFocus();
            item.editor.selectAll();
            keyClick("N", Qt.ShiftModifier);
            keyClick("o");
            keyClick(Qt.Key_Return);
            tryCompare(item, "text", "Later");
        }

        function test_the_wheel_moves_a_page_and_stops_at_its_ends() {
            const item = made(page);
            compare(item.contentY, 0);
            mouseWheel(item, 100, 100, 0, 120);
            wait(200);
            compare(item.contentY, 0);
            mouseWheel(item, 100, 100, 0, -120);
            tryCompare(item, "contentY", 40 * Application.styleHints.wheelScrollLines);
            for (let i = 0; i < 9; ++i)
                mouseWheel(item, 100, 100, 0, -120);
            tryCompare(item, "contentY", item.contentHeight - item.height);
        }

        function test_what_gets_the_focus_by_keyboard_comes_into_view() {
            const item = made(page);
            const rows = item.contentItem.children[0].children[0].children;
            rows[7].forceActiveFocus(Qt.TabFocusReason);
            tryVerify(() => item.contentY > 0);
            wait(200);
            verify(rows[7].mapToItem(item, 0, 0).y + rows[7].height <= item.height);
        }

        function test_up_and_down_go_from_row_to_row() {
            const item = made(list);
            item.children[0].forceActiveFocus();
            keyClick(Qt.Key_Down);
            verify(item.children[1].activeFocus);
            keyClick(Qt.Key_Up);
            verify(item.children[0].activeFocus);
        }
    }
}
