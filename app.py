from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import streamlit as st
import streamlit.elements.image as st_image
from PIL import Image

from image_text_editor.editor import EditRequest, apply_text_edit, normalize_box
from image_text_editor.font_manager import list_fonts, load_font
from image_text_editor.image_io import image_to_png_bytes, open_uploaded_image


def _patch_streamlit_canvas_image_url() -> None:
    """Bridge streamlit-drawable-canvas to newer Streamlit image internals.

    streamlit-drawable-canvas 0.9.x calls streamlit.elements.image.image_to_url
    with the older Streamlit signature. Streamlit 1.53 still has the underlying
    function in module globals, but no longer exposes it as a module attribute.
    """
    if hasattr(st_image, "image_to_url"):
        return

    modern_image_to_url = st_image.marshall_images.__globals__.get("image_to_url")
    if modern_image_to_url is None:
        return

    def legacy_image_to_url(image, width, clamp, channels, output_format, image_id):
        layout_config = SimpleNamespace(width=width)
        return modern_image_to_url(
            image,
            layout_config,
            clamp,
            channels,
            output_format,
            image_id,
        )

    st_image.image_to_url = legacy_image_to_url


_patch_streamlit_canvas_image_url()

from streamlit_drawable_canvas import st_canvas


APP_ROOT = Path(__file__).parent
FONTS_DIR = APP_ROOT / "fonts"


def _ensure_edit_state(fonts) -> None:
    st.session_state.setdefault("edit_text", "새 텍스트를 입력하세요")
    st.session_state.setdefault("font_size", 36)
    st.session_state.setdefault("text_color", "#111111")
    st.session_state.setdefault("line_spacing", 6)
    st.session_state.setdefault("align_label", "왼쪽")
    st.session_state.setdefault("background_label", "주변 평균색")
    st.session_state.setdefault("background_color", "#FFFFFF")

    if fonts:
        font_names = [font_option.name for font_option in fonts]
        if st.session_state.get("font_name") not in font_names:
            st.session_state["font_name"] = font_names[0]


def _request_from_state(box, fonts):
    if box is None or not fonts:
        return None

    text = st.session_state.get("edit_text", "").strip()
    if not text:
        return None

    selected_font = next(
        (font_option for font_option in fonts if font_option.name == st.session_state.get("font_name")),
        fonts[0],
    )
    try:
        font = load_font(selected_font.path, int(st.session_state.get("font_size", 36)))
    except ValueError:
        return None

    align = {
        "왼쪽": "left",
        "가운데": "center",
        "오른쪽": "right",
    }.get(st.session_state.get("align_label"), "left")
    background_mode = "average" if st.session_state.get("background_label") == "주변 평균색" else "solid"

    return EditRequest(
        box=box,
        text=text,
        font=font,
        text_color=st.session_state.get("text_color", "#111111"),
        background_mode=background_mode,
        background_color=st.session_state.get("background_color", "#FFFFFF"),
        align=align,
        line_spacing=int(st.session_state.get("line_spacing", 6)),
    )


def _inject_layout_styles() -> None:
    st.markdown(
        """
        <style>
        .block-container {
            max-width: 1800px;
            padding-left: clamp(2rem, 4vw, 5rem);
            padding-right: clamp(2rem, 4vw, 5rem);
        }

        .st-key-edit_panel {
            position: fixed !important;
            top: 5.25rem;
            right: clamp(2rem, 4vw, 5rem);
            width: min(28vw, 460px);
            max-height: calc(100vh - 6.5rem);
            overflow-y: auto;
            padding: 1rem;
            z-index: 20;
            background: rgba(255, 255, 255, 0.98);
            border: 1px solid rgba(49, 51, 63, 0.16);
            border-radius: 8px;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
            scrollbar-gutter: stable;
        }

        @media (max-width: 1100px) {
            .st-key-edit_panel {
                position: static !important;
                width: auto;
                max-height: none;
                overflow-y: visible;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    st.set_page_config(page_title="image_text_editor", page_icon="ITE", layout="wide")
    _inject_layout_styles()
    st.title("Image Text Editor")

    uploaded_file = st.file_uploader(
        "이미지 업로드",
        type=["png", "jpg", "jpeg", "webp"],
    )
    fonts = list_fonts(FONTS_DIR)

    if uploaded_file is None:
        st.info("이미지를 업로드하면 편집을 시작할 수 있습니다.")
        return

    image_key = f"{uploaded_file.name}:{uploaded_file.size}"
    if st.session_state.get("uploaded_image_key") != image_key:
        st.session_state["uploaded_image_key"] = image_key
        st.session_state.pop("edited_image", None)
        st.session_state.pop("selected_box", None)
        st.session_state["edit_count"] = 0

    image = open_uploaded_image(uploaded_file)
    edited_image = st.session_state.get("edited_image")
    working_image = edited_image if isinstance(edited_image, Image.Image) else image
    _ensure_edit_state(fonts)

    preview_request = _request_from_state(st.session_state.get("selected_box"), fonts)
    preview_image = apply_text_edit(working_image, preview_request) if preview_request else working_image

    display_image, scale = _fit_for_canvas(preview_image, max_width=960, fill_width=True)

    left, right = st.columns([3, 1], gap="large")
    with left:
        st.subheader("작업 이미지")
        st.caption("수정할 텍스트 영역을 사각형으로 선택하세요. 여러 개를 그리면 마지막 사각형이 적용됩니다.")
        canvas_result = st_canvas(
            fill_color="rgba(255, 255, 255, 0.15)",
            stroke_width=2,
            stroke_color="#00A3FF",
            background_image=display_image,
            update_streamlit=True,
            height=display_image.height,
            width=display_image.width,
            drawing_mode="rect",
            key=f"image_canvas_{abs(hash(image_key))}_{st.session_state.get('edit_count', 0)}",
        )

    selected_box = _selected_box(canvas_result, scale, working_image.width, working_image.height)
    if selected_box:
        st.session_state["selected_box"] = selected_box
    active_box = selected_box or st.session_state.get("selected_box")

    with right:
        with st.container(key="edit_panel"):
            st.subheader("편집 패널")
            if active_box:
                st.caption(
                    f"선택 영역: x={active_box.x}, y={active_box.y}, "
                    f"w={active_box.width}, h={active_box.height}"
                )
            else:
                st.info("작업 이미지에서 수정할 텍스트 영역을 선택하세요.")

            edit_text = st.text_input(
                "새 텍스트",
                key="edit_text",
                disabled=active_box is None,
            )

            font = None
            if fonts:
                font_names = [font_option.name for font_option in fonts]
                selected_font_name = st.selectbox("폰트", options=font_names, key="font_name", disabled=active_box is None)
                selected_font = next(item for item in fonts if item.name == selected_font_name)
                font_size = st.slider("폰트 크기", min_value=8, max_value=180, key="font_size", disabled=active_box is None)
                try:
                    font = load_font(selected_font.path, font_size)
                except ValueError as exc:
                    st.error(str(exc))
            else:
                st.error("fonts 폴더에 한글 지원 .ttf 또는 .otf 폰트를 추가해야 텍스트를 렌더링할 수 있습니다.")

            text_color = st.color_picker("텍스트 색상", key="text_color", disabled=active_box is None)
            line_spacing = st.slider("줄간격", min_value=0, max_value=40, key="line_spacing", disabled=active_box is None)

            align_label = st.radio(
                "정렬",
                options=["왼쪽", "가운데", "오른쪽"],
                key="align_label",
                horizontal=False,
                disabled=active_box is None,
            )
            align = {"왼쪽": "left", "가운데": "center", "오른쪽": "right"}[align_label]

            background_label = st.radio(
                "배경 덮기",
                options=["주변 평균색", "지정 색상"],
                key="background_label",
                horizontal=False,
                disabled=active_box is None,
            )
            background_mode = "average" if background_label == "주변 평균색" else "solid"
            background_color = st.color_picker(
                "덮을 색상",
                key="background_color",
                disabled=active_box is None or background_mode == "average",
            )

            can_apply = active_box is not None and font is not None and bool(edit_text.strip())
            apply_clicked = st.button("적용", type="primary", disabled=not can_apply, width="stretch")
            reset_clicked = st.button(
                "초기화",
                disabled=not isinstance(edited_image, Image.Image),
                width="stretch",
            )

            if apply_clicked:
                request = EditRequest(
                    box=active_box,
                    text=edit_text,
                    font=font,
                    text_color=text_color,
                    background_mode=background_mode,
                    background_color=background_color,
                    align=align,
                    line_spacing=line_spacing,
                )
                st.session_state["edited_image"] = apply_text_edit(working_image, request)
                st.session_state["edit_count"] = st.session_state.get("edit_count", 0) + 1
                st.rerun()

            if reset_clicked:
                st.session_state.pop("edited_image", None)
                st.session_state.pop("selected_box", None)
                st.session_state["edit_count"] = st.session_state.get("edit_count", 0) + 1
                st.rerun()

            st.divider()
            st.download_button(
                "PNG 다운로드",
                data=image_to_png_bytes(working_image),
                file_name="edited_image.png",
                mime="image/png",
                width="stretch",
            )


def _fit_for_canvas(
    image: Image.Image,
    max_width: int = 920,
    fill_width: bool = False,
) -> tuple[Image.Image, float]:
    if image.width <= max_width and not fill_width:
        return image, 1.0

    scale = max_width / image.width
    display_size = (max_width, max(1, int(round(image.height * scale))))
    return image.resize(display_size, Image.Resampling.LANCZOS), scale


def _selected_box(canvas_result, scale: float, image_width: int, image_height: int):
    if not canvas_result.json_data:
        return None

    objects = canvas_result.json_data.get("objects", [])
    rectangles = [item for item in objects if item.get("type") == "rect"]
    if not rectangles:
        return None

    raw = rectangles[-1].copy()
    if scale != 1.0:
        for key in ("left", "top", "width", "height"):
            raw[key] = raw.get(key, 0) / scale
    return normalize_box(raw, image_width, image_height)


if __name__ == "__main__":
    main()
