extends SceneTree
## Deterministic 3D trace-viewer interaction test.
##
## No Studio server, model, classifier or external trace is required. A small
## synthetic trace drives the real MultiMesh, risk strip, emotion graph,
## navigation gizmo, keyboard camera shortcuts and screenshot writer.

const VIEWER_SCENE := preload("res://main.tscn")
var failures: Array[String] = []
var checks := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var viewer: Variant = VIEWER_SCENE.instantiate()
	viewer.standalone = false
	root.add_child(viewer)
	for _i in 4:
		await process_frame

	viewer.api = ""
	viewer.token = ""
	viewer.meta = {
		"model": "ui-e2e-synthetic",
		"neurons": 2,
		"labels": ["alpha", "beta", "gamma"],
		"features": [[], [], []],
		"emotions": {
			"names": ["focus", "calm"],
			"z": [[0.1, -0.2], [1.5, 0.4], [-0.3, 0.8]],
		},
		"mode": "relative",
		"legend": {"active": "active", "halluc": "flagged"},
		"order": "weight",
		"cells_note": "synthetic trace for UI testing",
	}
	viewer.theme = {
		"bg": "#080810",
		"active": "#48b6ff",
		"halluc": "#ff4d5a",
		"widgets": {},
	}
	viewer.n_frames = 3
	viewer.n_cells = 4
	viewer.n_layers = 2
	viewer.layer_of = PackedInt32Array([0, 0, 1, 1])
	viewer.neuron_of = PackedInt32Array([0, 1, 0, 1])
	viewer.intensity = PackedFloat32Array([
		0.1, 0.8, 0.2, 0.9,
		0.7, 0.4, 0.9, 0.3,
		0.2, 0.6, 0.5, 0.8,
	])
	viewer.state = PackedByteArray([
		1, 2, 0, 1,
		2, 1, 1, 0,
		0, 1, 2, 1,
	])
	viewer.prob = PackedFloat32Array([0.1, 0.9, 0.2])
	viewer.flagged_set = {1: true}
	viewer.threshold = 0.5

	for widget in [viewer.graph, viewer.jewel, viewer.gizmo, viewer.search]:
		widget.set_theme_data(viewer.theme)
	viewer._build(2)
	viewer._widget_data()
	viewer._layout_tracks()
	viewer.gizmo.visible = true
	viewer.gizmo.size = Vector2(96, 236)
	viewer.gizmo.queue_redraw()
	for _i in 3:
		await process_frame

	_check(viewer.cells.multimesh != null, "synthetic trace builds the neuron MultiMesh")
	_check(viewer.flags != null and viewer.flags.multimesh != null,
		"flagged-neuron overlay MultiMesh is built")
	_check(viewer.n_frames == 3 and viewer.n_cells == 4,
		"trace metadata establishes the expected frame and cell counts")

	# Layer filtering changes the real instance transforms, not just a label.
	viewer.set_layer_range(1, 1)
	var layer_zero_determinant: float = viewer.cells.multimesh.get_instance_transform(0).basis.determinant()
	var layer_one_determinant: float = viewer.cells.multimesh.get_instance_transform(2).basis.determinant()
	_check(is_zero_approx(layer_zero_determinant),
		"layer filter hides cells below the selected range")
	_check(layer_one_determinant > 0.0,
		"layer filter keeps cells inside the selected range")
	viewer.set_layer_range(0, 1)

	# The bottom risk strip and emotion graph seek through their UI input
	# handlers and the viewer's connected seek signal.
	viewer.strip.size = Vector2(600, 46)
	var strip_click := InputEventMouseButton.new()
	strip_click.button_index = MOUSE_BUTTON_LEFT
	strip_click.pressed = true
	strip_click.position = Vector2(600, 20)
	viewer.strip._gui_input(strip_click)
	_check(viewer.frame == 2, "risk-strip pointer input seeks to the final frame")

	viewer.graph.size = Vector2(420, 54)
	var graph_click := InputEventMouseButton.new()
	graph_click.button_index = MOUSE_BUTTON_LEFT
	graph_click.pressed = true
	graph_click.position = Vector2(210, 20)
	viewer.graph._gui_input(graph_click)
	_check(viewer.frame == 1, "emotion-graph pointer input seeks through its signal")

	# Keyboard shortcuts use the same handler as the running 3D viewport.
	var right := InputEventKey.new()
	right.keycode = KEY_RIGHT
	right.pressed = true
	viewer._unhandled_input(right)
	_check(viewer.frame == 2, "Right advances one trace frame")
	var left := InputEventKey.new()
	left.keycode = KEY_LEFT
	left.pressed = true
	viewer._unhandled_input(left)
	_check(viewer.frame == 1, "Left moves back one trace frame")

	var space := InputEventKey.new()
	space.keycode = KEY_SPACE
	space.pressed = true
	viewer.playing = true
	viewer._unhandled_input(space)
	_check(not viewer.playing, "Space pauses trace playback")
	viewer._unhandled_input(space)
	_check(viewer.playing, "Space resumes trace playback")

	# Click the navigation gizmo's actual axis ball and button hit regions.
	var right_ball := Vector2.ZERO
	for item in viewer.gizmo.balls:
		if str(item[1]) == "right":
			right_ball = item[0]
			break
	_check(right_ball != Vector2.ZERO, "navigation gizmo exposes a right-axis hit target")
	if right_ball != Vector2.ZERO:
		var axis_click := InputEventMouseButton.new()
		axis_click.button_index = MOUSE_BUTTON_LEFT
		axis_click.pressed = true
		axis_click.position = right_ball
		viewer.gizmo._gui_input(axis_click)
		_check(is_equal_approx(viewer.yaw, PI / 2.0), "clicking the right-axis ball selects the right view")

	var frame_rect := _gizmo_button_rect(viewer.gizmo, "frame")
	_check(frame_rect.size != Vector2.ZERO, "navigation gizmo exposes its Frame button")
	if frame_rect.size != Vector2.ZERO:
		var frame_click := InputEventMouseButton.new()
		frame_click.button_index = MOUSE_BUTTON_LEFT
		frame_click.pressed = true
		frame_click.position = frame_rect.get_center()
		viewer.gizmo._gui_input(frame_click)
		_check(viewer.target == viewer.center, "Frame button fits the whole trace")

	var before_zoom: float = viewer.dist
	var wheel := InputEventMouseButton.new()
	wheel.button_index = MOUSE_BUTTON_WHEEL_UP
	wheel.pressed = true
	viewer.gizmo._gui_input(wheel)
	_check(viewer.dist < before_zoom, "navigation-gizmo wheel input zooms the 3D camera")

	var projection_before: int = viewer.cam.projection
	var projection_rect := _gizmo_button_rect(viewer.gizmo, "proj")
	_check(projection_rect.size != Vector2.ZERO, "navigation gizmo exposes its projection button")
	if projection_rect.size != Vector2.ZERO:
		var projection_click := InputEventMouseButton.new()
		projection_click.button_index = MOUSE_BUTTON_LEFT
		projection_click.pressed = true
		projection_click.position = projection_rect.get_center()
		viewer.gizmo._gui_input(projection_click)
		_check(viewer.cam.projection != projection_before,
			"projection button switches perspective and orthographic modes")

	var sway_before: bool = viewer.sway_on
	var sway_rect := _gizmo_button_rect(viewer.gizmo, "sway")
	if sway_rect.size != Vector2.ZERO:
		var sway_click := InputEventMouseButton.new()
		sway_click.button_index = MOUSE_BUTTON_LEFT
		sway_click.pressed = true
		sway_click.position = sway_rect.get_center()
		viewer.gizmo._gui_input(sway_click)
		_check(viewer.sway_on != sway_before, "Sway button toggles automatic camera movement")

	var shot: String = viewer.screenshot()
	_check(not shot.is_empty() and FileAccess.file_exists(shot),
		"Screenshot control writes a PNG into user://shots")
	if not shot.is_empty() and FileAccess.file_exists(shot):
		DirAccess.remove_absolute(shot)

	print("GODOT-3D-SMOKE checks=%d failures=%d" % [checks, failures.size()])
	for failure in failures:
		push_error(failure)
	viewer.queue_free()
	_finish()


func _gizmo_button_rect(gizmo, name: String) -> Rect2:
	for item in gizmo.buttons:
		if str(item[1]) == name:
			return item[0] as Rect2
	return Rect2()


func _check(ok: bool, description: String) -> void:
	checks += 1
	if not ok:
		failures.append(description)


func _finish() -> void:
	quit(1 if not failures.is_empty() else 0)
