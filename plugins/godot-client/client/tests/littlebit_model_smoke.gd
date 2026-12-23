extends SceneTree
## Real GUI path: connect to Studio, select the LittleBit GGUF and submit chat through the visible Send action.

const APP_SCENE := preload("res://app.tscn")
var failures: Array[String] = []
var checks := 0
var app: Variant
var model_id := ""
var last_answer := ""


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
    # TabContainer visibility/focus changes are applied on the next frame.
    # Yield before selecting and activating controls on that page.
    await process_frame
    var selected := _select_metadata(app.ui.chatmodel, model_id)
    _check(selected, "the LittleBit model can be selected in the native Chat UI")
    if not selected:
        _write_report(_result_report("", "model selection failed"))
        _finish()
        return

    app.ui.chatin.text = "Reply with one short sentence: say hello."
    await process_frame
    var send_button := _find_button(app, "Send")
    var send_visible := send_button != null and send_button.is_visible_in_tree() and send_button.is_inside_tree()
    _check(send_visible, "the native Send action is visible in the active Chat page")
    if not send_visible:
        _write_report(_result_report("", "Send action was not visible in Chat"))
        _finish()
        return

    await _activate_by_keyboard(send_button)
    # Distinguish a missed UI activation from a slow or failed inference call.
    var submitted := await _wait_seconds(func(): return app.chat_msgs.size() >= 1, 5.0)
    _check(submitted, "the keyboard-activated Send action submits the user message")
    if not submitted:
        _write_report(_result_report("", "Send did not submit a user message"))
        _finish()
        return

    var request_finished := await _wait_seconds(_chat_request_finished, 120.0)
    var answer := ""
    if app.chat_msgs.size() >= 2:
        answer = str(app.chat_msgs[1].get("content", ""))
    last_answer = answer
    var log_text: String = str(app.ui.chatlog.get_parsed_text())
    _check(request_finished and app.chat_msgs.size() >= 2 and not answer.strip_edges().is_empty(),
        "the visible Chat action receives a non-empty LittleBit reply")
    _check(log_text.contains("HTTP ") == false and log_text.to_lower().contains("error:") == false,
        "the native conversation contains no API error")
    _check(log_text.contains(answer) if answer != "" else false,
        "the generated answer is visible in the native conversation view")

    _write_report(_result_report(answer, "" if request_finished else "chat request timed out"))
    print("GODOT-LITTLEBIT-CLIENT-SMOKE " + JSON.stringify(_result_report(answer, "")))
    _finish()


func _chat_request_finished() -> bool:
    var current_log: String = str(app.ui.chatlog.get_parsed_text()).to_lower()
    return app.chat_msgs.size() >= 2 or current_log.contains("http ") or current_log.contains("error:")


func _result_report(answer: String, reason: String) -> Dictionary:
    return {
        "schema": "omnicortex.littlebit-client-smoke/1",
        "client": "godot-native",
        "model": model_id,
        "reply_characters": answer.length(),
        "checks": checks,
        "failures": failures + ([reason] if reason != "" else []),
        "status": "passed" if failures.is_empty() and reason == "" else "failed"
    }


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
    var reply_file := FileAccess.open(path.get_base_dir().path_join("godot-chat-reply.txt"), FileAccess.WRITE)
    if reply_file != null:
        reply_file.store_string(last_answer + "\n")
        reply_file.close()


func _finish() -> void:
    quit(1 if not failures.is_empty() else 0)
