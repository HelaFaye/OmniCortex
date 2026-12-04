extends SceneTree
## Headless interaction smoke test for the native Godot client.
##
## Exercises every top-level and grouped tab, walks every available option,
## toggles reversible controls, and invokes the local-only New chat action.
## Network-backed actions are deliberately not invoked without a fake Studio.

const APP_SCENE := preload("res://app.tscn")
var failures: Array[String] = []
var checks := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var app := APP_SCENE.instantiate()
	root.add_child(app)
	for _i in range(4):
		await process_frame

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

	_check(_titles(top) == ["Connect", "Chat", "Models", "Tasks", "Studio", "Settings", "Setup"],
		"all top-level tabs are present: " + str(_titles(top)))
	for i in top.get_tab_count():
		top.current_tab = i
		await process_frame
		_check(top.get_current_tab_control() != null,
			"top-level tab opens: " + top.get_tab_title(i))

	for tabs in containers:
		if tabs == top:
			continue
		var titles := _titles(tabs)
		if titles == ["Jobs", "Projects"] or titles == ["Features", "Review", "3D", "Lab"]:
			_check(true, "group navigation exists: " + str(titles))
			for i in tabs.get_tab_count():
				tabs.current_tab = i
				await process_frame
				_check(tabs.get_current_tab_control() != null,
					"group page opens: " + tabs.get_tab_title(i))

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

	var buttons: Array[Button] = []
	var options: Array[OptionButton] = []
	var checks_boxes: Array[CheckBox] = []
	var edits: Array[LineEdit] = []
	_collect_controls(app, buttons, options, checks_boxes, edits)
	_check(buttons.size() >= 10, "interactive buttons discovered: %d" % buttons.size())
	_check(edits.size() >= 4, "connection and chat text fields discovered: %d" % edits.size())

	for button in buttons:
		_check(not button.text.strip_edges().is_empty(),
			"button has a visible label: " + str(button.get_path()))

	for option in options:
		if option.item_count == 0:
			continue
		var original := option.selected
		for i in option.item_count:
			option.select(i)
			_check(option.selected == i, "option can be selected: " + str(option.get_path()))
		if original >= 0:
			option.select(original)

	for checkbox in checks_boxes:
		var original := checkbox.button_pressed
		checkbox.button_pressed = not original
		_check(checkbox.button_pressed != original, "checkbox toggles: " + str(checkbox.get_path()))
		checkbox.button_pressed = original

	# New chat is a local action and is safe without a Studio connection.
	var new_chat := app.find_child("*", true, false)
	var new_chat_button: Button
	for button in buttons:
		if button.text == "New chat":
			new_chat_button = button
			break
	_check(new_chat_button != null, "New chat action is available")
	if new_chat_button != null:
		new_chat_button.pressed.emit()
		_check(true, "New chat action can be invoked")

	print("GODOT-UI-SMOKE checks=%d failures=%d" % [checks, failures.size()])
	for failure in failures:
		push_error(failure)
	_finish()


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
		boxes: Array[CheckBox], edits: Array[LineEdit]) -> void:
	if node is Button:
		buttons.append(node)
	if node is OptionButton:
		options.append(node)
	if node is CheckBox:
		boxes.append(node)
	if node is LineEdit:
		edits.append(node)
	for child in node.get_children():
		_collect_controls(child, buttons, options, boxes, edits)


func _check(ok: bool, description: String) -> void:
	checks += 1
	if not ok:
		failures.append(description)


func _finish() -> void:
	quit(1 if not failures.is_empty() else 0)
