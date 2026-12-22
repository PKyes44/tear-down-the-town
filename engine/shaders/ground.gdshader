// 지면: 풀밭 + 폐허 주변 흙·진흙 얼룩, 채도 낮춤 (CLAUDE.md 12장: 미완성 구역은 채도 낮고 빈 터·잡초).
// ruin_center / ruin_radius 로 폐허 영향 범위를 정한다. 부지가 완성되면 ruin_amount 를 0 으로 내린다 (4e).
shader_type spatial;
render_mode diffuse_burley;

uniform vec3 grass : source_color = vec3(0.42, 0.50, 0.30);
uniform vec3 dry_grass : source_color = vec3(0.50, 0.48, 0.33);
uniform vec3 dirt : source_color = vec3(0.36, 0.30, 0.23);
uniform vec3 mud : source_color = vec3(0.22, 0.18, 0.14);
uniform vec2 ruin_center = vec2(0.0, 0.0);
uniform float ruin_radius = 7.5;
uniform float ruin_amount : hint_range(0.0, 1.0) = 1.0;
uniform float ruin_desat = 0.35;

uniform vec3 road : source_color = vec3(0.47, 0.40, 0.30);
uniform vec3 river_bank : source_color = vec3(0.30, 0.27, 0.21);

varying vec3 wp;
varying float grass_amt;  // 지형 메쉬: COLOR.r = 1 - 길 (색 없는 평면은 흰색 = 풀밭)
varying float open_amt;   // COLOR.g = 1 - 숲 (숲 바닥: 솔잎·그늘진 흙)
uniform vec3 forest_floor : source_color = vec3(0.27, 0.25, 0.17);

float hash12(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash12(i), hash12(i + vec2(1, 0)), f.x), mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), f.x), f.y);
}

float fbm(vec2 p) {
	float s = 0.0;
	float a = 0.5;
	for (int i = 0; i < 4; i++) {
		s += a * vnoise(p);
		p *= 2.1;
		a *= 0.5;
	}
	return s / 0.9375;
}

void vertex() {
	wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	grass_amt = COLOR.r;
	open_amt = COLOR.g;
}

void fragment() {
	vec2 q = wp.xz;
	float var_ = fbm(q * 0.35);
	vec3 c = mix(grass, dry_grass, smoothstep(0.35, 0.75, var_));
	c *= mix(0.88, 1.05, fbm(q * 3.0));

	float near = (1.0 - smoothstep(ruin_radius * 0.45, ruin_radius, distance(q, ruin_center))) * ruin_amount;
	float patches = smoothstep(0.38, 0.62, fbm(q * 0.9 + 3.0) + near * 0.35);
	c = mix(c, dirt * mix(0.85, 1.1, fbm(q * 5.0)), patches * near);
	float puddle = smoothstep(0.6, 0.75, fbm(q * 1.6 + 9.0)) * near;
	c = mix(c, mud, puddle * 0.8);

	c = mix(c, forest_floor * mix(0.8, 1.1, fbm(q * 1.3 + 2.0)), smoothstep(0.2, 0.8, 1.0 - open_amt));
	// 흙길 (지형 메쉬만), 강둑 아래는 젖은 흙
	c = mix(c, road * mix(0.88, 1.08, fbm(q * 2.2 + 4.0)), (1.0 - grass_amt) * smoothstep(0.2, 0.5, fbm(q * 4.0) + (1.0 - grass_amt) * 0.6));
	c = mix(c, river_bank * mix(0.8, 1.05, fbm(q * 3.0)), smoothstep(-0.25, -0.6, wp.y));

	float g = dot(c, vec3(0.3333));
	c = mix(c, vec3(g), ruin_desat * near);

	ALBEDO = c;
	ROUGHNESS = mix(0.95, 0.6, puddle);
}
