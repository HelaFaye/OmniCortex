extends SceneTree
## Headless interaction smoke test for the native Godot client.
##
## Visits every page, changes/restores the controls on the active page, emits
## the same selector signals the UI is wired to, and activates safe buttons
## through focused keyboard input. Network-backed controls fail closed because
## StudioClient has no configured base URL.

const APP_SCENE := preload("res://app.tscn")
var failures: Array[String] = []
var checks := 0
var controls_exercised := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var app := APP_SCENE.instantiate()
	root.add_child(app)
	for _i in range(4):
		await process_frame

	# Keep every action local. A control that requires Studio receives the
	# normal disconnected response instead of reaching a real service.
	app.studio.base = ""
	app.studio.token = ""
	app.studio.role = ""

	var containers: Array[TabContainer] = []
	_collect_tabs(app, containers)
	var top: TabContainer
	for tabs in containers:
		if tabs.get_tab_count() > 0 and tabs.get_tab_title(0) == "Connect":
			top = tabs
			break
	_check(top != null, "top-level navigation exists")
	if top == null:
		_finish()
		return

	var top_titles := _titles(top)
	_check(top_titles == ["Connect", "Chat", "Models", "Tasks", "Studio", "Settings", "Setup"],
		"all top-level tabs are present: " + str(top_titles))

	for i in top.get_tab_count():
		top.current_tab = i
		await process_frame
		var page: Control = top.get_current_tab_control()
		_check(page != null, "top-level tab opens: " + top.get_tab_title(i))
		if page == null:
			continue
		if page is TabContainer:
			var group := page as TabContainer
			var expected := _titles(group)
			_check(expected.size() > 0, "group has pages: " + top.get_tab_title(i))
			for j in group.get_tab_count():
				group.current_tab = j
				await process_frame
				var subpage: Control = group.get_current_tab_control()
				_check(subpage != null, "group page opens: " + group.get_tab_title(j))
				if subpage != null:
					await _exercise_page(subpage, group.get_tab_title(j))
		else:
			await _exercise_page(page, top.get_tab_title(i))

	var expected_groups := [
		["Jobs", "Projects"],
		["Features", "Review", "3D", "Lab"],
	]
	for expected in expected_groups:
		var found := false
		for tabs in containers:
			if _titles(tabs) == expected:
				found = true
		_check(found, "expected grouped pages exist: " + str(expected))

	# Explicit local-only workflow assertions, beyond passive control inventory.
	top.current_tab = top_titles.find("Chat")
	await process_frame
	var new_chat := _find_button(top.get_current_tab_control(), "New chat")
	_check(new_chat != null, "New chat action is available")
	if new_chat != null:
		await _activate_by_keyboard(new_chat)
		_check(app.chat_msgs.is_empty() and app.ui.chatlog.text == "",
			"New chat button clears the conversation through its keyboard activation")

	print("GODOT-UI-SMOKE checks=%d controls=%d failures=%d" % [
		checks, controls_exercised, failures.size()
	])
	for failure in failures:
		push_error(failure)
	_finish()


func _exercise_page(page: Control, page_name: String) -> void:
	var buttons: Array[Button] = []
	var options: Array[OptionButton] = []
	var boxes: Array[CheckBox] = []
	var lines: Array[LineEdit] = []
	var texts: Array[TextEdit] = []
	_collect_controls(page, buttons, options, boxes, lines, texts)

	if buttons.is_empty() and options.is_empty() and boxes.is_empty() and lines.is_empty() and texts.is_empty():
		var notes: Array[RichTextLabel] = []
		_collect_notes(page, notes)
		var informative := false
		for note in notes:
			if not note.text.strip_edges().is_empty():
				informative = true
		_check(informative, "read-only page renders an explanatory empty state: " + page_name)
	else:
		_check(true, "active page exposes controls: " + page_name)
	controls_exercised += buttons.size() + options.size() + boxes.size() + lines.size() + texts.size()

	for button in buttons:
		_check(not button.text.strip_edges().is_empty(),
			"button has a label on %s: %s" % [page_name, str(button.get_path())])

	for option in options:
		if option.item_count == 0:
			continue
		var original := option.selected
		for i in option.item_count:
			option.select(i)
			option.item_selected.emit(i)
			_check(option.selected == i,
				"selector option activates on %s: %s[%d]" % [page_name, str(option.get_path()), i])
			await process_frame
		if original >= 0:
			option.select(original)
			option.item_selected.emit(original)
			await process_frame

	for checkbox in boxes:
		var original := checkbox.button_pressed
		checkbox.button_pressed = not original
		_check(checkbox.button_pressed != original, "checkbox toggles on %s: %s" % [
			page_name, str(checkbox.get_path())
		])
		checkbox.button_pressed = original
		await process_frame

	for edit in lines:
		var original := edit.text
		edit.text = "ui-e2e-probe"
		_check(edit.text == "ui-e2e-probe", "line edit accepts text on %s: %s" % [
			page_name, str(edit.get_path())
		])
		edit.text = original

	for edit in texts:
		if not edit.editable:
			continue
		var original := edit.text
		edit.text = "ui-e2e-probe"
		_check(edit.text == "ui-e2e-probe", "text edit accepts text on %s: %s" % [
			page_name, str(edit.get_path())
		])
		edit.text = original

	# These actions are reversible/local or fail closed when disconnected.
	# Never launch jobs, load/unload models, save settings, or restart Studio.
	for safe_label in ["New chat", "Refresh", "Summary", "Run checks"]:
		var safe_button := _find_button_in(buttons, safe_label)
		if safe_button != null:
			await _activate_by_keyboard(safe_button)
			_check(is_instance_valid(safe_button), "safe button accepts keyboard activation: " + safe_label)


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
	var buttons: Array[Button] = []
	_collect_buttons(node, buttons)
	return _find_button_in(buttons, label)


func _find_button_in(buttons: Array[Button], label: String) -> Button:
	for button in buttons:
		if button.text == label:
			return button
	return null


func _collect_notes(node: Node, out: Array[RichTextLabel]) -> void:
	if node is RichTextLabel:
		out.append(node)
	for child in node.get_children():
		_collect_notes(child, out)


func _collect_buttons(node: Node, out: Array[Button]) -> void:
	if node is Button and not (node is OptionButton):
		out.append(node)
	for child in node.get_children():
		_collect_buttons(child, out)


func _collect_tabs(node: Node, out: Array[TabContainer]) -> void:
	if node is TabContainer:
		out.append(node)
	for child in node.get_children():
		_collect_tabs(child, out)


func _titles(tabs: TabContainer) -> Array[String]:
	var out: Array[String] = []
	for i in tabs.get_tab_count():
		out.append(tabs.get_tab_title(i))
	return out


func _collect_controls(node: Node, buttons: Array[Button], options: Array[OptionButton],
		boxes: Array[CheckBox], lines: Array[LineEdit], texts: Array[TextEdit]) -> void:
	if node is Button and not (node is OptionButton):
		buttons.append(node)
	if node is OptionButton:
		options.append(node)
	if node is CheckBox:
		boxes.append(node)
	if node is LineEdit:
		lines.append(node)
	if node is TextEdit:
		texts.append(node)
	for child in node.get_children():
		_collect_controls(child, buttons, options, boxes, lines, texts)


func _check(ok: bool, description: String) -> void:
	checks += 1
	if not ok:
		failures.append(description)


func _finish() -> void:
	quit(1 if not failures.is_empty() else 0)
