extends Node
## 스킬 상태 (autoload "Skills"). 스킬 트리 데이터 = data/skills.json, 화면 = scripts/skill_tree.gd (Tab).
## - SP 로 노드 레벨을 산다. 비용 = 단계별 고정 (tier_cost). 초기화는 무료, 쓴 SP 전부 돌려받음 (CLAUDE.md 3장).
## - 선행 조건: 2단계 이상은 같은 갈래 바로 아래 단계 노드를 1레벨 이상 찍어야 함 (+ requires).
## - 단계 개방: 2단계 = 부지 4, 3단계 = 부지 8, 최종 = 부지 12 완성 후.
##   프로토타입에서는 부지 완성이 없어서 PROTOTYPE_IGNORE_GATES 로 단계 개방만 건너뛰고,
##   시작 SP(prototype_sp)를 살 수 있는 노드 전부보다 많이 준다 (2026-12-17 사용자 요청: 스킬 기능 막지 말 것).
## - pending 노드(4c 복원, 4d 재건, 최종)는 그 시스템이 생기기 전까지 살 수 없다 (찍어도 체감 없는 노드 금지).
## - 효과는 stat 값으로 읽는다: Skills.stat("carry_max") 등. 바뀌면 changed 신호.

signal changed

const DATA := "res://data/skills.json"
const PROTOTYPE_IGNORE_GATES := true
const DEBUG_SP_STEP := 5  ## F6: 시험용 SP 추가

var data: Dictionary = {}
var nodes: Array = []          ## data["nodes"]
var by_id: Dictionary = {}     ## id -> node
var levels: Dictionary = {}    ## id -> 산 레벨
var sp := 0                    ## 남은 SP
var earned := 0                ## 받은 SP 합계 (초기화하면 sp = earned)
var plots_done := 0            ## 완성한 부지 수 (4e 에서 갱신)
var reset_allowed := true      ## 초기화는 작업장 안에서만 (Workshop 이 매 프레임 갱신)


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS  # 스킬창이 게임을 멈춰도 F6 이 듣게
	data = JSON.parse_string(FileAccess.get_file_as_string(DATA))
	nodes = data["nodes"]
	for n in nodes:
		by_id[n["id"]] = n
	earned = int(data.get("prototype_sp", 0))
	sp = earned


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("debug_add_sp"):
		add_sp(DEBUG_SP_STEP)


# ---- 상태 ----

func level(id: String) -> int:
	return int(levels.get(id, 0))


func max_level(id: String) -> int:
	return (by_id[id].get("values", [1]) as Array).size()


func cost(id: String) -> int:
	return int(data["tier_cost"][str(int(by_id[id]["tier"]))])


func spent() -> int:
	var s := 0
	for id in levels:
		s += cost(id) * int(levels[id])
	return s


func gate_plots(tier: int) -> int:
	return int(data["tier_gate_plots"].get(str(tier), 0))


func can_buy(id: String) -> String:
	## "ok" | "pending" | "max" | "gate" | "prereq" | "sp"
	var n: Dictionary = by_id[id]
	if n.has("pending"):
		return "pending"
	if level(id) >= max_level(id):
		return "max"
	if not PROTOTYPE_IGNORE_GATES and plots_done < gate_plots(int(n["tier"])):
		return "gate"
	if not prereq_met(id):
		return "prereq"
	if sp < cost(id):
		return "sp"
	return "ok"


func prereq_met(id: String) -> bool:
	var n: Dictionary = by_id[id]
	for r in n.get("requires", []):
		if level(r) < 1:
			return false
	var tier := int(n["tier"])
	if tier <= 1 or n["branch"] == "final":
		return true
	# 바로 아래 단계에서 1레벨 이상. 아래 단계가 모두 준비 중(pending)이면 그 단계는 건너뛴다
	var any_open := false
	for m in nodes:
		if m["branch"] != n["branch"] or int(m["tier"]) != tier - 1:
			continue
		if level(m["id"]) >= 1:
			return true
		if not m.has("pending"):
			any_open = true
	if not any_open:
		return prereq_met_below(n["branch"], tier - 1)
	return false


func prereq_met_below(branch: String, tier: int) -> bool:
	## 준비 중인 단계를 건너뛸 때: 그보다 아래 단계 조건을 본다
	if tier <= 1:
		return true
	for m in nodes:
		if m["branch"] == branch and int(m["tier"]) == tier - 1 and level(m["id"]) >= 1:
			return true
	return false


func buy(id: String) -> bool:
	if can_buy(id) != "ok":
		return false
	sp -= cost(id)
	levels[id] = level(id) + 1
	changed.emit()
	return true


func reset() -> void:
	## 무료 초기화: 산 레벨을 모두 지우고 받은 SP 를 전부 돌려준다
	levels.clear()
	sp = earned
	changed.emit()


func add_sp(n: int) -> void:
	earned += n
	sp += n
	changed.emit()


# ---- 효과 ----

func stat(name: String, base: Variant = null) -> float:
	## 기본값(base, 없으면 skills.json base) 에서 시작해 이 stat 을 가진 노드 중 가장 좋은 값을 쓴다
	var v: float = float(base) if base != null else float(data["base"].get(name, 0.0))
	var lower: bool = name in data.get("lower_better", [])
	for n in nodes:
		if n.get("stat", "") != name or level(n["id"]) < 1:
			continue
		var x := float(n["values"][level(n["id"]) - 1])
		v = minf(v, x) if lower else maxf(v, x)
	return v


func node_value(id: String, lv: int) -> float:
	## 노드가 레벨 lv 일 때 그 stat 값 (lv 0 = 기본값)
	var n: Dictionary = by_id[id]
	if lv <= 0:
		return float(data["base"].get(n.get("stat", ""), 0.0))
	return float(n["values"][lv - 1])


## 불 값 스킬. 대입하면 SP 없이 레벨만 바꾼다 (테스트용)
var double_jump: bool:
	get:
		return stat("double_jump") > 0.0
	set(on):
		_force("u_double_jump", on)
var collapse: bool:
	get:
		return stat("collapse") > 0.0
	set(on):
		_force("d_collapse", on)
var air_jumps: int:
	get:
		return int(stat("air_jumps"))


func _force(id: String, on: bool) -> void:
	if on:
		levels[id] = 1
	else:
		levels.erase(id)
	changed.emit()
