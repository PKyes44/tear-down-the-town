extends Node
## 임시 효과음: 코드로 합성 (에셋 아님, AI 생성기 사용 안 함). 나중에 실제 녹음/제작음으로 교체.

const RATE := 22050

var _streams := {}
var _players: Array[AudioStreamPlayer] = []
var _next := 0


func _ready() -> void:
	_streams["pop"] = _tone([[520.0, 880.0]], 0.07, 0.35, 0.0)        # 뽑기: 짧게 올라가는 '뽁'
	_streams["thud"] = _tone([[130.0, 90.0]], 0.12, 0.5, 0.15)        # 위에 얹힘: 둔한 '툭'
	_streams["lock"] = _tone([[180.0, 180.0], [150.0, 150.0]], 0.09, 0.4, 0.25)  # 위험 잠김: 낮은 두 번 '덜컥'
	_streams["place"] = _tone([[300.0, 240.0]], 0.06, 0.4, 0.3)       # 지지대 설치
	_streams["done"] = _tone([[523.0, 523.0], [659.0, 659.0], [784.0, 1046.0]], 0.16, 0.4, 0.0)  # 빈 터 · 완성
	_streams["undo"] = _tone([[660.0, 440.0]], 0.07, 0.3, 0.0)
	for i in 4:
		var p := AudioStreamPlayer.new()
		add_child(p)
		_players.append(p)


func play(name: String) -> void:
	if not _streams.has(name):
		return
	var p := _players[_next]
	_next = (_next + 1) % _players.size()
	p.stream = _streams[name]
	p.play()


func _tone(parts: Array, seg_len: float, vol: float, noise: float) -> AudioStreamWAV:
	## parts = [[시작 주파수, 끝 주파수], ...] 를 이어 붙인 사인파 + 약간의 잡음, 빠른 감쇠.
	var data := PackedByteArray()
	var phase := 0.0
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for part in parts:
		var n := int(seg_len * RATE)
		for i in n:
			var t := float(i) / n
			var f: float = lerpf(part[0], part[1], t)
			phase += TAU * f / RATE
			var env := (1.0 - t) * (1.0 - t) * minf(1.0, i / 60.0)
			var v := (sin(phase) * (1.0 - noise) + rng.randf_range(-1, 1) * noise) * env * vol
			var s := int(clampf(v, -1.0, 1.0) * 32767.0)
			data.append(s & 0xFF)
			data.append((s >> 8) & 0xFF)
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = RATE
	w.stereo = false
	w.data = data
	return w
