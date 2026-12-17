// 소품(작업장 등) 재질 셰이더. 텍스처 없이 절차적으로 나무·쇠·돌·너와·구리·가죽·코르크·물 질감을 그린다.
// 메쉬 UV 에는 부품 로컬 좌표가 구워져 있다 (blender/props/workshop.py _local_uv):
//   UV  = (긴 축 좌표 m, 부품 seed 0..1),  UV2 = (나머지 두 축 좌표 m)
// 그래서 나뭇결은 판자 방향대로, 망치 자국·얼룩은 부품마다 다르게 나온다.
shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

// kind: 0 나무, 1 쇠, 2 돌, 3 너와, 4 구리, 5 가죽, 6 코르크, 7 물, 8 숯불(발광, 일렁임)
uniform int kind = 0;
uniform vec3 albedo : source_color = vec3(0.5);
uniform float bump_strength = 1.0;

varying vec3 lp;     // 부품 로컬 (a, b, along)
varying float seed;
varying vec3 wpos;

float hash13(vec3 p) {
	p = fract(p * 0.1031);
	p += dot(p, p.zyx + 31.32);
	return fract((p.x + p.y) * p.z);
}

float vnoise(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(mix(hash13(i), hash13(i + vec3(1, 0, 0)), f.x), mix(hash13(i + vec3(0, 1, 0)), hash13(i + vec3(1, 1, 0)), f.x), f.y),
		mix(mix(hash13(i + vec3(0, 0, 1)), hash13(i + vec3(1, 0, 1)), f.x), mix(hash13(i + vec3(0, 1, 1)), hash13(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}

float fbm(vec3 p) {
	float s = 0.0, a = 0.5, n = 0.0;
	for (int i = 0; i < 4; i++) {
		s += a * vnoise(p);
		n += a;
		p *= 2.03;
		a *= 0.5;
	}
	return s / n;
}

// 세포 노이즈 (망치 자국, 돌 알갱이): 가장 가까운 점까지 거리
float cells(vec3 p) {
	vec3 i = floor(p);
	vec3 f = fract(p);
	float d = 1.0;
	for (int x = -1; x <= 1; x++)
	for (int y = -1; y <= 1; y++)
	for (int z = -1; z <= 1; z++) {
		vec3 o = vec3(float(x), float(y), float(z));
		vec3 r = o + vec3(hash13(i + o), hash13(i + o + 7.1), hash13(i + o + 3.3)) - f;
		d = min(d, dot(r, r));
	}
	return sqrt(d);
}

void vertex() {
	lp = vec3(UV2.x, UV2.y, UV.x);
	seed = UV.y;
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec3 bump(vec3 n, vec3 vtx, float h, vec3 view) {
	// 높이 h 의 화면 미분으로 노멀 기울이기 (brick.gdshader 와 같은 방식, 기울기 상한)
	vec3 dpdx = dFdx(vtx);
	vec3 dpdy = dFdy(vtx);
	float dhx = dFdx(h);
	float dhy = dFdy(h);
	vec3 r1 = cross(dpdy, n);
	vec3 r2 = cross(n, dpdx);
	float det = dot(dpdx, r1);
	vec3 g = sign(det) * (dhx * r1 + dhy * r2);
	float gmax = abs(det) * 0.6;
	float gl = length(g);
	if (gl > gmax) g *= gmax / max(gl, 1e-12);
	return normalize(abs(det) * n - g);
}

void fragment() {
	vec3 p = lp + vec3(seed * 17.3, seed * 5.1, seed * 11.7);
	float px = length(fwidth(lp));  // 1픽셀 크기 (m): 멀면 잔무늬를 평균으로
	vec3 c = albedo;
	float rough = 0.85;
	float metal = 0.0;
	float h = 0.0;
	float spec = 0.3;

	if (kind == 0 || kind == 3) {
		// 나무: 판자마다 명도·색조 차이, 결(긴 축으로 늘인 노이즈), 나이테 줄, 옹이
		float tone = mix(0.82, 1.12, seed);
		vec3 tint = mix(vec3(1.0), vec3(1.06, 0.97, 0.9), fract(seed * 7.3));
		float fiber = fbm(vec3(p.x * 70.0, p.y * 70.0, p.z * 2.5));
		fiber = mix(fiber, 0.5, smoothstep(0.004, 0.012, px));
		float ring = fract((length(p.xy + vec2(0.4, 0.9)) * 18.0 + fbm(p * vec3(2.0, 2.0, 0.6)) * 3.0));
		ring = smoothstep(0.0, 0.15, ring) * (1.0 - smoothstep(0.55, 1.0, ring));
		ring = mix(ring, 0.6, smoothstep(0.01, 0.03, px));
		float knot = 1.0 - smoothstep(0.0, 0.035, length(vec2(p.x - floor(p.x * 3.0 + 0.5) / 3.0, (p.z - floor(p.z * 1.3 + 0.5) / 1.3) * 0.5)));
		knot *= step(0.72, hash13(floor(vec3(p.x * 3.0, 0.0, p.z * 1.3) + 0.5)));
		float g = 0.62 * fiber + 0.38 * ring;
		c = albedo * tone * tint * mix(0.72, 1.1, g);
		c = mix(c, albedo * 0.45, knot * 0.8);
		// 큰 얼룩 (손때·물 자국)
		float blot = smoothstep(0.5, 0.78, fbm(p * 1.7 + 3.0));
		c *= 1.0 - 0.22 * blot;
		// 바닥 가까이 어둡게 (흙·그을음)
		c *= mix(0.8, 1.0, smoothstep(0.0, 0.35, wpos.y));
		rough = mix(0.92, 0.72, g) + 0.05 * blot;
		h = (fiber * 0.7 + ring * 0.3) * 0.0012 - knot * 0.0008;
		spec = 0.25;
		if (kind == 3) {  // 너와: 볕·비에 바래서 회색 + 이끼 점
			float weather = smoothstep(0.35, 0.75, fbm(p * 4.0 + 9.0));
			c = mix(c, vec3(dot(c, vec3(0.333))) * 1.05, 0.35 + 0.25 * weather);
			float moss = smoothstep(0.66, 0.8, fbm(p * 9.0 + 2.0));
			c = mix(c, vec3(0.28, 0.36, 0.17), moss * 0.6);
			rough = 0.95;
		}
	} else if (kind == 1 || kind == 4) {
		// 쇠·구리: 망치 자국(세포), 미세 긁힘, 녹/녹청, 거칠기 얼룩
		float dimple = cells(p * 28.0);
		dimple = mix(dimple, 0.5, smoothstep(0.004, 0.015, px));
		float scratch = fbm(vec3(p.x * 300.0, p.y * 4.0, p.z * 4.0));
		scratch = mix(scratch, 0.5, smoothstep(0.001, 0.004, px));
		float patina = smoothstep(0.6, 0.8, fbm(p * 11.0 + seed * 9.0));
		if (kind == 1) {
			c = albedo * mix(0.75, 1.25, dimple) * mix(0.9, 1.1, scratch);
			c = mix(c, vec3(0.30, 0.15, 0.07), patina * 0.6);  // 녹
			c *= vec3(1.0, 0.97, 0.93);  // 단조 쇠의 따뜻한 검정 (실내에선 하늘 반사가 파랗게 뜨지 않게 금속도 낮춤)
			metal = mix(0.55, 0.1, patina);
			rough = mix(0.5, 0.72, dimple) + patina * 0.2 + (scratch - 0.5) * 0.12;
		} else {
			c = albedo * mix(0.8, 1.15, dimple);
			c = mix(c, vec3(0.28, 0.52, 0.42), patina * 0.55);  // 녹청
			metal = mix(0.95, 0.15, patina);
			rough = mix(0.28, 0.45, dimple) + patina * 0.4;
		}
		h = (dimple * 0.0015) + scratch * 0.0002;
		spec = 0.5;
	} else if (kind == 2) {
		// 돌: 돌마다 색 차이, 알갱이, 어두운 틈, 이끼 약간
		float tone = mix(0.82, 1.15, seed);
		vec3 tint = mix(vec3(1.0), vec3(1.05, 1.0, 0.92), fract(seed * 5.7));
		float grain = fbm(p * 18.0);
		float pits = 1.0 - smoothstep(0.0, 0.18, cells(p * 14.0));
		float big = fbm(p * 3.0 + 4.0);
		c = albedo * tone * tint * mix(0.78, 1.12, grain) * mix(0.9, 1.08, big);
		c *= 1.0 - 0.35 * pits;
		float moss = smoothstep(0.7, 0.82, fbm(p * 6.0 + 1.0)) * (1.0 - smoothstep(0.0, 1.2, wpos.y));
		c = mix(c, vec3(0.3, 0.38, 0.18), moss * 0.7);
		rough = 0.92;
		h = grain * 0.002 - pits * 0.0015;
		spec = 0.2;
	} else if (kind == 5) {
		float wr = fbm(p * vec3(25.0, 25.0, 6.0));
		c = albedo * mix(0.75, 1.15, wr);
		rough = mix(0.55, 0.8, wr);
		h = wr * 0.0012;
	} else if (kind == 6) {
		float dots = 1.0 - smoothstep(0.0, 0.25, cells(p * 90.0));
		float g = fbm(p * 40.0);
		c = albedo * mix(0.85, 1.1, g) * (1.0 - 0.3 * dots);
		rough = 0.97;
		h = -dots * 0.0006;
	} else if (kind == 7) {
		float t = TIME * 0.35;
		float w = fbm(vec3(wpos.x * 6.0 + t, wpos.z * 6.0 - t * 0.7, t));
		c = albedo * mix(0.85, 1.1, w);
		rough = 0.05;
		h = w * 0.004;
		spec = 0.6;
	}

	vec3 emit = vec3(0.0);
	if (kind == 8) {
		// 숯불: 뜨거운 틈(밝은 주황~노랑) + 식은 재(어두움), 천천히 일렁임
		float t = TIME * 0.6;
		float heat = fbm(vec3(wpos.x * 14.0, wpos.z * 14.0, t));
		float crack = 1.0 - smoothstep(0.0, 0.22, cells(vec3(wpos.x * 22.0, wpos.z * 22.0, t * 0.3)));
		float k = clamp(heat * 1.2 - 0.2 + crack * 0.5, 0.0, 1.0);
		c = mix(vec3(0.08, 0.05, 0.04), vec3(0.5, 0.15, 0.04), k);
		emit = mix(vec3(0.0), mix(vec3(0.9, 0.18, 0.02), vec3(1.0, 0.5, 0.12), k * k), k * k) * 0.9;
		rough = 0.9;
		h = 0.0;
	}
	EMISSION = emit;
	float facing = abs(dot(NORMAL, VIEW));
	NORMAL = bump(NORMAL, VERTEX, h * bump_strength * smoothstep(0.15, 0.45, facing), VIEW);
	ALBEDO = c;
	ROUGHNESS = clamp(rough, 0.03, 1.0);
	METALLIC = metal;
	SPECULAR = spec;
}
