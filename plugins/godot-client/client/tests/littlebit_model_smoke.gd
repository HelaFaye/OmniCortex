extends SceneTree
## Real GUI path: connect to Studio, select the LittleBit GGUF and submit chat through the visible Send action.

const APP_SCENE := preload("res://app.tscn")
var failures: Array[String] = []
var checks := 0
var app: Variant
var model_id := ""


func _initialize() -> void:
    call_deferred("_run")


func _run() -> void:
    app = APP_SCENE.instantiate()
    root.add_child(app)
    for _i in 6:
        await process_frame

    var base := OS.get_environment("OC_LITTLEBIT_STUDIO")
    var token := OS.get_environment("OC_STUDIO_TOKEN")
    model_id = OS.get_environment("OC_LITTLEBIT_MODEL")
    _check(base != "" and token != "" and model_id != "", "CI supplies Studio, token and pinned LittleBit model id")
    if failures.size() > 0:
        _finish()
        return

    var connection := {"done": false, "ok": false}
    app.studio.connect_to(base, token, "", func(ok: bool):
        connection.done = true
        connection.ok = ok
    )
    var connected := await _wait_seconds(func(): return connection.done, 30.0)
    _check(connected and connection.ok and app.studio.role == "owner",
        "Connect action reaches the authenticated Studio API")
    if not connected or not connection.ok:
        _finish()
        return

    var model_loaded := func(): return app.models.any(func(m): return str(m.get("id", "")) == model_id)
    var loaded := await _wait_seconds(model_loaded, 60.0)
    _check(loaded, "the real LittleBit GGUF appears in the native model picker")
    if not loaded:
        _finish()
        return

    app._go("Chat")
    var selected := _select_metadata(app.ui.chatmodel, model_id)
    _check(selected, "the LittleBit model can be selected in the native Chat UI")
    if not selected:
        _finish()
        return

    app.ui.chatin.text = "Reply with one short sentence: say hello."
    var send_button := _find_button(app, "Send")
    _check(send_button != null, "the native Send action is present")
    if send_button != null:
        await _activate_by_keyboard(send_button)

    var replied := await _wait_seconds(
        func(): return app.chat_msgs.size() >= 2 and str(app.chat_msgs[1].get("content", "")).strip_edges() != "",
        180.0
    )
    var answer := ""
    if app.chat_msgs.size() >= 2:
        answer = str(app.chat_msgs[1].get("content", ""))
    _check(replied, "the visible Chat action receives and renders a non-empty LittleBit reply")
    _check(answer.find("error:") < 0 and answer.find("HTTP ") < 0,
        "the rendered response is not an API error")
    _check(app.ui.chatlog.get_parsed_text().contains(answer) if answer != "" else false,
        "the generated answer is visible in the native conversation view")

    var report := {
        "schema": "omnicortex.littlebit-client-smoke/1",
        "client": "godot-native",
        "model": model_id,
        "reply_characters": answer.length(),
        "checks": checks,
        "failures": failures,
        "status": "passed" if failures.is_empty() else "failed"
    }
    _write_report(report)
    print("GODOT-LITTLEBIT-CLIENT-SMOKE " + JSON.stringify(report))
    _finish()


func _wait_seconds(predicate: Callable, seconds: float) -> bool:
    var deadline := Time.get_ticks_msec() + int(seconds * 1000.0)
    while Time.get_ticks_msec() < deadline:
        if predicate.call():
            return true
        await process_frame
    return predicate.call()


func _select_metadata(option: OptionButton, value: String) -> bool:
    for i in option.item_count:
        if str(option.get_item_metadata(i)) == value:
            option.select(i)
            option.item_selected.emit(i)
            return true
    return false


func _find_button(node: Node, label: String) -> Button:
    if node is Button and not (node is OptionButton) and node.text == label:
        return node
    for child in node.get_children():
        var found := _find_button(child, label)
        if found != null:
            return found
    return null


func _activate_by_keyboard(button: Button) -> void:
    button.grab_focus()
    var down := InputEventKey.new()
    down.keycode = KEY_ENTER
    down.pressed = true
    Input.parse_input_event(down)
    await process_frame
    var up := InputEventKey.new()
    up.keycode = KEY_ENTER
    up.pressed = false
    Input.parse_input_event(up)
    await process_frame


func _check(ok: bool, description: String) -> void:
    checks += 1
    if not ok:
        failures.append(description)
        push_error(description)


func _write_report(report: Dictionary) -> void:
    var path := OS.get_environment("OC_LITTLEBIT_GODOT_REPORT")
    if path == "":
        return
    var file := FileAccess.open(path, FileAccess.WRITE)
    if file != null:
        file.store_string(JSON.stringify(report, "\t") + "\n")
        file.close()


func _finish() -> void:
    quit(1 if not failures.is_empty() else 0)
