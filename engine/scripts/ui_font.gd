class_name UiFont
## 한글 UI 글꼴. 지금은 시스템 글꼴 (Windows 맑은 고딕 등). 스팀덱 출시 전에 글꼴 파일 동봉 필요.

static var _font: Font


static func korean() -> Font:
	if _font == null:
		var f := SystemFont.new()
		f.font_names = PackedStringArray(["Malgun Gothic", "맑은 고딕", "Noto Sans CJK KR", "Noto Sans KR",
				"Apple SD Gothic Neo", "NanumGothic", "WenQuanYi Zen Hei"])
		f.font_weight = 600
		_font = f
	return _font
