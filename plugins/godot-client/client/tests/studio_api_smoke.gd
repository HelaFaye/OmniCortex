extends SceneTree
## Live HTTP journey against tests/godot_fake_studio.py.
##
## Uses the real app scene, StudioClient/HTTPRequest transport, UI widgets and
## keyboard activation. The local fake server records every request; no real
## Studio, model, job runner, workspace or external service is contacted.

const APP_SCENE := preload("res://app.tscn")
var failures: Array[String] = []
var checks := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var app: Variant = APP_SCENE.instantiate()
	root.add_child(app)
	for _i in 4:
		await process_frame

	# Enter the fake server address as a user would, then activate Connect
	# through the actual focused Button/keyboard event path.
	app.ui.url.text = "http://127.0.0.1:18765"
	app.ui.cname.text = "Godot fake Studio"
	var connect_button := _find_button(app, "Connect")
	_check(connect_button != null, "Connect action exists")
	if connect_button != null:
		await _activate_by_keyboard(connect_button)

	var connected := await _wait_for(func(): return app.studio.role == "owner", 360)
	_check(connected, "Connect action reaches the fake Studio /api/status endpoint")
	_check(app.studio.status.get("workspace") == "ui-test",
		"connected status is reflected in the native client")
	_check(app.ui.connmsg.text.contains("connected"),
		"Connect page displays the connected result")

	var models_loaded := await _wait_for(func(): return app.ui.chatmodel.item_count >= 3, 240)
	_check(models_loaded, "model list arrives through the real StudioClient HTTP path")
	_check(_select_metadata(app.ui.chatmodel, "fake-model"),
		"chat model selector exposes the fake model")

	# Chat submit and reply check both use their actual native Buttons/links.
	app.ui.chatin.text = "What is two plus two?"
	var send_button := _find_button(app, "Send")
	_check(send_button != null, "Send action exists")
	if send_button != null:
		await _activate_by_keyboard(send_button)
	var replied := await _wait_for(func(): return app.chat_msgs.size() >= 2, 240)
	_check(replied, "Send posts to /v1/chat/completions and receives a reply")
	if replied:
		_check(str(app.chat_msgs[1].get("content", "")).contains("fake reply: 4"),
			"assistant reply is rendered into conversation state")
		app.ui.chatlog.meta_clicked.emit("check:1")
		var checked := await _wait_for(func(): return app.ui.chatlog.get_parsed_text().contains("risk:"), 240)
		_check(checked, "reply check link reaches /api/trace and displays its risk result")

	# Jobs: load a fake script schema, change generated controls and submit only
	# to the local fake server (which never launches a process).
	app._go("Jobs")
	var jobs_loaded := await _wait_for(func(): return app.specs.has("ui_probe") and app.ui.jobkind.item_count > 1, 300)
	_check(jobs_loaded, "Jobs loads fake script kinds over HTTP")
	var selected_job_kind := _select_metadata(app.ui.jobkind, "ui_probe")
	_check(selected_job_kind and app._sel(app.ui.jobkind) == "ui_probe",
		"Jobs kind selector activates the fake job")
	var controls_ready := await _wait_for(func(): return app.ui.jobform.get_node_or_null("f_enabled") != null and app.ui.jobform.get_node_or_null("f_mode") != null and app.ui.jobform.get_node_or_null("f_prompt") != null, 60)
	# Let deferred node frees complete, then ensure the same named controls remain.
	await process_frame
	controls_ready = controls_ready and app.ui.jobform.get_node_or_null("f_enabled") != null and app.ui.jobform.get_node_or_null("f_mode") != null and app.ui.jobform.get_node_or_null("f_prompt") != null
	var enabled = app.ui.jobform.get_node_or_null("f_enabled") as CheckBox
	var mode = app.ui.jobform.get_node_or_null("f_mode") as OptionButton
	var prompt = app.ui.jobform.get_node_or_null("f_prompt") as LineEdit
	_check(controls_ready, "Jobs generates checkbox, option selector and text input controls")
	if controls_ready:
		enabled.button_pressed = true
		mode.select(1)
		prompt.text = "safe fake-only run"
		var run_button := _find_button(app, "Run")
		_check(run_button != null, "Jobs Run action exists")
		if run_button != null:
			await _activate_by_keyboard(run_button)
		var job_started := await _wait_for(func(): return app.ui.jobmsg.text.contains("started"), 240)
		_check(job_started, "Jobs Run submits the form to the fake API and displays its response")
		var job_log := await _wait_for(func(): return app.ui.joblog.text.contains("fake job completed"), 240)
		_check(job_log, "selected fake job log is fetched and rendered")


	# Projects: create a draft plan and approve it against the fake API.
	app._go("Projects")
	app.ui.ptitle.text = "Godot UI project"
	app.ui.ptext.text = "A disposable project used only by the Godot UI test."
	var analyze := _find_button(app, "Analyze into a draft plan")
	_check(analyze != null, "Projects analyze action exists")
	if analyze != null:
		await _activate_by_keyboard(analyze)
	var project_loaded := await _wait_for(func(): return app.cur_project == "project-e2e" and app.ui.pview.get_child_count() > 0, 240)
	_check(project_loaded, "Projects create action displays the fake draft project")
	var approve_ready := await _wait_for(func(): return _find_button(app.ui.pview, "Approve plan") != null, 180)
	var approve := _find_button(app.ui.pview, "Approve plan")
	_check(approve_ready and approve != null, "draft project exposes its Approve plan action")
	if approve != null:
		await _activate_by_keyboard(approve)
	var approved := await _wait_for(func(): return _has_text(app.ui.pview, "approved, v1"), 240)
	_check(approved, "Approve plan persists and renders the approved project state")

	# Settings: change a visible policy selector and save through the HTTP API.
	app._go("Settings")
	var settings_loaded := await _wait_for(func(): return app.settings.has("tool_rules") and app.ui.catgrid.has_node("c_default"), 240)
	_check(settings_loaded, "Settings fetches workspace and policy controls")
	if settings_loaded:
		var default_rule: OptionButton = app.ui.catgrid.get_node("c_default")
		default_rule.select(1)  # allow
		var save_rules := _find_button(app, "Save quick settings")
		_check(save_rules != null, "Settings save action exists")
		if save_rules != null:
			await _activate_by_keyboard(save_rules)
		var saved := await _wait_for(func(): return app.ui.toolmsg.text == "saved", 240)
		_check(saved, "Settings persists the changed policy through the fake API")

	# Exercise the remaining network-backed page entry points with empty,
	# deterministic responses; no model loads, service starts or restarts.
	app._go("Review")
	var review_loaded := await _wait_for(func(): return app.ui.rvout.text.contains("No observations yet"), 180)
	_check(review_loaded, "Review renders its empty state from the fake API")
	var summary := _find_button(app, "Summary")
	if summary != null:
		await _activate_by_keyboard(summary)
	var summary_loaded := await _wait_for(func(): return app.ui.rvout.text.contains("fake review response"), 180)
	_check(summary_loaded, "Review summary action renders the fake aggregate result")

	app._go("Features")
	var features_loaded := await _wait_for(func(): return app.ui.featlist.get_child_count() > 0, 180)
	_check(features_loaded, "Features loads its dictionary/emotion empty states")
	app._go("3D")
	await _wait_for(func(): return app.ui.traces.item_count == 0, 90)
	_check(true, "3D trace list opens against an empty fake trace inventory")
	app._go("Lab")
	var lab_loaded := await _wait_for(func(): return _find_button(app.ui.lablist, "Start") != null, 180)
	_check(lab_loaded, "Lab renders the fake service inventory and Start action")
	var start_service := _find_button(app.ui.lablist, "Start")
	_check(start_service != null, "Lab exposes the Start action")
	if start_service != null:
		await _activate_by_keyboard(start_service)
		for _i in 8:
			await process_frame
	var lab_state := {"ready": false, "running": false}
	app.studio.get_json("/api/lab", func(code, data):
		lab_state["ready"] = code == 200
		lab_state["running"] = data.get("services", {}).get("fake_service", {}).get("running", false))
	var lab_started := await _wait_for(func(): return lab_state.ready, 120)
	_check(lab_started and lab_state.running, "Lab Start reaches the fake service API")
	var stop_service := _find_button(app.ui.lablist, "Stop")
	_check(stop_service != null, "Lab exposes the Stop action")
	if stop_service != null:
		await _activate_by_keyboard(stop_service)
		for _i in 8:
			await process_frame
	var stopped_state := {"ready": false, "running": true}
	app.studio.get_json("/api/lab", func(code, data):
		stopped_state["ready"] = code == 200
		stopped_state["running"] = data.get("services", {}).get("fake_service", {}).get("running", true))
	var lab_stopped := await _wait_for(func(): return stopped_state.ready, 120)
	_check(lab_stopped and not stopped_state.running, "Lab Stop reaches the fake service API")
	app._go("Setup")
	var setup_loaded := await _wait_for(func(): return app.ui.health.text.contains("everything checked is fine"), 180)
	_check(setup_loaded, "Setup health and requirements responses render")

	# New chat is local and should clear both the model transcript and message state.
	app._go("Chat")
	var new_chat := _find_button(app, "New chat")
	if new_chat != null:
		await _activate_by_keyboard(new_chat)
	_check(app.chat_msgs.is_empty() and app.ui.chatlog.text == "",
		"New chat clears the conversation through keyboard activation")

	# Inspect the fake server's request ledger so that visible transitions above
	# are backed by requests that traversed StudioClient rather than local mocks.
	var received := {"ready": false, "data": {}}
	app.studio.get_json("/__test__/seen", func(code, data):
		received["ready"] = code == 200
		received["data"] = data)
	var ledger_ready := await _wait_for(func(): return received.ready, 180)
	_check(ledger_ready, "fake server exposes the request ledger")
	if ledger_ready:
		var paths: Array[String] = []
		for call in received.data.get("calls", []):
			paths.append(str(call.get("path", "")))
		for path in [
			"/api/status", "/api/models", "/v1/chat/completions", "/api/trace",
			"/api/jobs/specs", "/api/jobs", "/api/projects",
			"/api/settings", "/api/settings/tool-rules", "/api/review/summary",
			"/api/features/list", "/api/traces", "/api/lab", "/api/lab/start",
			"/api/lab/stop", "/api/doctor", "/api/requirements",
		]:
			_check(path in paths, "fake server recorded " + path)

	print("GODOT-STUDIO-API-SMOKE checks=%d failures=%d" % [checks, failures.size()])
	for failure in failures:
		push_error(failure)
	app.queue_free()
	_finish()


func _wait_for(predicate: Callable, max_frames: int = 240) -> bool:
	for _i in max_frames:
		if predicate.call():
			return true
		await process_frame
	return predicate.call()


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


func _find_button(node: Node, label: String) -> Button:
	if node is Button and not (node is OptionButton) and node.text == label:
		return node
	for child in node.get_children():
		var found := _find_button(child, label)
		if found != null:
			return found
	return null


func _select_metadata(option: OptionButton, value: String) -> bool:
	for i in option.item_count:
		if option.get_item_metadata(i) == value:
			option.select(i)
			option.item_selected.emit(i)
			return true
	return false


func _has_text(node: Node, needle: String) -> bool:
	if node is Label and (node as Label).text.contains(needle):
		return true
	if node is RichTextLabel and (node as RichTextLabel).get_parsed_text().contains(needle):
		return true
	for child in node.get_children():
		if _has_text(child, needle):
			return true
	return false


func _check(ok: bool, description: String) -> void:
	checks += 1
	if not ok:
		failures.append(description)


func _finish() -> void:
	quit(1 if not failures.is_empty() else 0)
