// 블록 하이라이트 겹그림 (붕괴 예측 빨강, 먼저 뜯을 블록 노랑). 블록 메쉬를 살짝 키워 반투명으로 덮는다.
//   INSTANCE COLOR  = 표시 색 (a = 불투명도)
//   INSTANCE_CUSTOM.r = 흔들림 세기 (0..1)
shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_back, shadows_disabled;

uniform float grow = 0.006;
uniform float shake_amp = 0.007;
uniform float shake_speed = 42.0;

varying vec4 col;

void vertex() {
	col = COLOR;
	float sh = INSTANCE_CUSTOM.r;
	float ph = float(INSTANCE_ID) * 1.73;
	VERTEX += NORMAL * grow;
	VERTEX.x += sin(TIME * shake_speed + ph) * shake_amp * sh;
	VERTEX.z += cos(TIME * shake_speed * 1.13 + ph) * shake_amp * sh;
}

void fragment() {
	float rim = 1.0 - abs(dot(NORMAL, VIEW));
	float pulse = 0.85 + 0.15 * sin(TIME * 9.0);   // 빨강 벽돌 위에서도 보이게 깜빡임
	ALBEDO = col.rgb * (1.0 + 0.4 * rim);
	ALPHA = col.a * (0.55 + 0.45 * rim) * pulse;
}
