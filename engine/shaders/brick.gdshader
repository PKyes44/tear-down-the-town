// 블록 셰이더 1개 (CLAUDE.md 6장: 메쉬는 흰색, 색은 인스턴스 색, 낡음은 셰이더 마스크).
// 재질 = 칠한 나무 · 거친 제재목 (2026-12-17 결정, design/DECISIONS.md). Blender 룩데브 값과 맞춘다.
//   INSTANCE COLOR  = (rgb 팔레트 색 linear, a 블록 고유 seed 0..1)
//   INSTANCE_CUSTOM = (r 더러움, g 금, b 이끼, a 진흙: 원래 자리 높이로 미리 계산)
// 무늬·얼룩은 모두 블록 로컬 좌표 + seed 기준이다. 들거나 떨어뜨려도 건물에 있을 때와 똑같이 보인다 (2026-12-17).
// 블록 로컬 좌표: 긴 축 = -Z (glTF), 위 = +Y.
shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

uniform float roughness_base = 0.9;
uniform float specular_amount = 0.08;
uniform float ring_weight = 0.2;
uniform float fiber_weight = 0.8;
uniform float ring_scale = 1.2;
uniform float ring_distortion = 2.0;
uniform vec3 fiber_scale = vec3(135.0, 135.0, 4.5); // Blender 매핑 (45, 45, 1.5) × 노이즈 scale 3
uniform float grain_contrast = 0.42;
uniform float bump_strength = 1.0;
uniform float bump_distance = 0.002;
uniform vec3 dirt_color : source_color = vec3(0.36, 0.31, 0.25);
uniform vec3 moss_color : source_color = vec3(0.30, 0.42, 0.18);
uniform float dirt_shade = 0.78;
uniform float crack_shade = 0.88;
uniform vec3 mud_color : source_color = vec3(0.22, 0.18, 0.13);   // 바닥 진흙
uniform vec3 raw_wood : source_color = vec3(0.62, 0.52, 0.40);    // 페인트 벗겨진 맨나무
uniform float streak_amount = 0.85;   // 위에서 흘러내린 물때
uniform float ruin_desat = 0.45;      // 더러움(aging.r) 0.45 이상에서 채도를 이만큼 낮춤
uniform float edge_wear = 0.8;        // 모서리 페인트 벗겨짐

varying vec3 lp;
varying vec4 aging;
varying vec3 base_col;
varying vec3 seed;
varying vec3 ln;

float up_face(vec3 n) {
	return clamp(normalize(n).y, 0.0, 1.0);
}

float hash13(vec3 p) {
	p = fract(p * 0.1031);
	p += dot(p, p.zyx + 31.32);
	return fract((p.x + p.y) * p.z);
}

float vnoise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash13(i);
	float b = hash13(i + vec3(1, 0, 0));
	float c = hash13(i + vec3(0, 1, 0));
	float d = hash13(i + vec3(1, 1, 0));
	float e = hash13(i + vec3(0, 0, 1));
	float g = hash13(i + vec3(1, 0, 1));
	float h = hash13(i + vec3(0, 1, 1));
	float k = hash13(i + vec3(1, 1, 1));
	return mix(mix(mix(a, b, f.x), mix(c, d, f.x), f.y), mix(mix(e, g, f.x), mix(h, k, f.x), f.y), f.z);
}

float fbm3(vec3 p) {
	float s = 0.0;
	float a = 0.5;
	float n = 0.0;
	for (int i = 0; i < 3; i++) {
		s += a * vnoise(p);
		n += a;
		p *= 2.03;
		a *= 0.55;
	}
	return s / n;
}

void vertex() {
	lp = VERTEX;
	aging = INSTANCE_CUSTOM;
	float id = COLOR.a * 4096.0;
	seed = vec3(hash13(vec3(id, 1.7, 3.1)), hash13(vec3(id, 5.3, 0.2)), hash13(vec3(id, 2.9, 7.7)));
	base_col = COLOR.rgb * mix(0.9, 1.06, seed.x); // 블록마다 명도 0.9~1.06
	ln = NORMAL;
}

void fragment() {
	vec3 p = lp + seed * vec3(3.7, 2.9, 5.3); // 블록마다 결 위치를 다르게
	float px = length(fwidth(lp));             // 화면 1픽셀이 덮는 길이 (m): 멀면 잔결을 평균값으로

	// 나이테: 긴 축(Z)을 중심으로 한 고리 + 노이즈 왜곡
	float rn = fbm3(p * ring_scale * 1.2);
	float n = length(p.xy) * 20.0 * ring_scale + ring_distortion * (2.0 * rn - 1.0);
	float ring = fract(n / 6.2831853);
	ring = mix(ring, 0.5, smoothstep(0.3, 0.9, px * 20.0 * ring_scale / 6.2831853 * 4.0));

	// 곧은 섬유결: 긴 축으로 늘인 노이즈
	float fiber = clamp((fbm3(p * fiber_scale) - 0.5) * 1.8 + 0.5, 0.0, 1.0);
	float fiber_fade = smoothstep(0.25, 0.8, px * fiber_scale.x * 0.5);
	fiber = mix(fiber, 0.5, fiber_fade);

	float h = ring_weight * ring + fiber_weight * fiber;
	float bright = mix(1.0 - grain_contrast, 1.0, h);

	// 범프 (높이 미분으로 노멀 기울이기)
	// 비스듬히 보는 면(창 윗면, 아치 안쪽 곡면)에서는 미분이 불안정해 노멀이 뒤집힌다 → 범프를 끈다
	float facing = abs(dot(NORMAL, VIEW));
	// 섬유결 1개가 화면에서 몇 픽셀 이상일 때만 범프 (그보다 작으면 픽셀마다 노멀이 튀어 노이즈가 된다)
	float bump_fade = 1.0 - smoothstep(0.04, 0.12, px * fiber_scale.x);
	float hb = h * bump_distance * bump_strength * bump_fade * smoothstep(0.15, 0.45, facing);
	vec3 dpdx = dFdx(VERTEX);
	vec3 dpdy = dFdy(VERTEX);
	float dhx = dFdx(hb);
	float dhy = dFdy(hb);
	vec3 r1 = cross(dpdy, NORMAL);
	vec3 r2 = cross(NORMAL, dpdx);
	float det = dot(dpdx, r1);
	vec3 grad = sign(det) * (dhx * r1 + dhy * r2);
	float gmax = abs(det) * 0.6; // 기울기 상한: 노멀이 최대 약 30도까지만 기울게
	float glen = length(grad);
	if (glen > gmax) {
		grad *= gmax / max(glen, 1e-12);
	}
	NORMAL = normalize(abs(det) * NORMAL - grad);

	vec3 c = base_col * bright;

	// ── 낡음 (aging.r = 더러움 정도 0..1: 폐허의 ok 블록도 바탕 때가 있다) ──
	float grime = aging.r;

	// 모서리 페인트 벗겨짐: 베벨(노멀이 축에서 벗어난 곳)에서 맨나무가 드러난다
	vec3 an = abs(normalize(ln));
	float edge = 1.0 - max(max(an.x, an.y), an.z);
	float chip = smoothstep(0.08, 0.22, edge) * step(0.42, fbm3(p * 14.0 + 5.0));
	c = mix(c, raw_wood * mix(0.8, 1.0, bright), clamp(chip * edge_wear * grime, 0.0, 1.0));

	// 얼룩진 흙빛 + 전체 어둡게
	float dirt_m = grime * smoothstep(0.25, 0.65, fbm3(p * 9.0) + 0.2);
	c = mix(c, dirt_color, 0.6 * dirt_m);
	c *= mix(1.0, dirt_shade, grime);

	// 큰 얼룩: 그을음·물 자국 (블록 로컬 + seed, 멀리서도 보이는 크기)
	vec3 q = lp + seed * 13.0;
	float macro = smoothstep(0.42, 0.72, fbm3(q * vec3(1.1, 0.7, 1.1) + 17.0));
	c = mix(c, dirt_color * 0.55, 0.55 * macro * grime);

	// 위에서 흘러내린 물때: 블록 세로(로컬 Y)로 길게 늘인 줄무늬
	float streak = fbm3(vec3(q.x * 16.0, q.y * 1.2, q.z * 16.0));
	streak = smoothstep(0.42, 0.68, streak) * grime * streak_amount * (1.0 - up_face(ln));
	c = mix(c, dirt_color * 0.6, streak);

	// 블록 아래쪽 이음매에 낀 때
	float seam = 1.0 - smoothstep(0.0, 0.05, lp.y);
	c *= 1.0 - 0.35 * seam * grime;

	// 땅 가까이 튄 진흙 (원래 자리 높이로 미리 계산한 aging.a)
	float mud = aging.a * smoothstep(0.35, 0.6, fbm3(q * 6.0) + 0.15);
	c = mix(c, mud_color, clamp(mud * grime * 0.85, 0.0, 0.85));

	// 금: 가는 어두운 선
	float cn = fbm3(p * vec3(7.0, 7.0, 3.0) + 11.0);
	float crack_line = (1.0 - smoothstep(0.0, 0.012, abs(cn - 0.5))) * step(0.45, vnoise(p * 2.0 + 3.0));
	c *= mix(1.0, crack_shade, aging.g);
	c *= 1.0 - 0.5 * crack_line * aging.g;

	// 이끼: 위를 보는 면과 낮은 층에 덩어리로
	float up = clamp(normalize(ln).y * 0.5 + 0.5, 0.0, 1.0);
	float moss_m = aging.b * smoothstep(0.45, 0.7, fbm3(p * 5.0 + 7.0) + (up - 0.5) * 0.35);
	c = mix(c, moss_color, clamp(moss_m * 0.85, 0.0, 0.7));

	// 미완성 구역 채도 낮춤 (CLAUDE.md 12장)
	float g = dot(c, vec3(0.3333));
	c = mix(c, vec3(g), ruin_desat * clamp(grime / 0.45, 0.0, 1.0));

	ALBEDO = c;
	ROUGHNESS = clamp(mix(roughness_base + 0.08, roughness_base - 0.06, h) + 0.08 * aging.r, 0.0, 1.0);
	SPECULAR = specular_amount;
}
