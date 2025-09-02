from pptx import Presentation
from pptx.util import Pt, Inches
from pptx.dml.color import RGBColor


def create_ppt(title, points, filename="output.pptx"):
    """
    Create a professional PPT in Dr. Reddy's brand color palette:
    - Purple (Primary)
    - Teal/Green (Secondary)
    - White & Light Gray (Backgrounds)
    - Coral/Orange (Highlights)
    """

    prs = Presentation()

    # --- Brand Colors (approx) ---
    PRIMARY_PURPLE = RGBColor(94, 42, 132)   # #5E2A84
    SECONDARY_TEAL = RGBColor(0, 185, 163)   # #00B9A3
    ACCENT_CORAL = RGBColor(255, 112, 67)    # #FF7043
    TEXT_DARK = RGBColor(40, 40, 40)         # dark gray for readability
    BG_LIGHT = RGBColor(244, 244, 244)       # light gray background

    # --- Title Slide ---
    slide_layout = prs.slide_layouts[5]  # blank layout
    slide = prs.slides.add_slide(slide_layout)

    # Background
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = PRIMARY_PURPLE

    # Title Text
    left, top, width, height = Inches(1), Inches(2.5), Inches(8), Inches(2)
    textbox = slide.shapes.add_textbox(left, top, width, height)
    tf = textbox.text_frame
    p = tf.add_paragraph()
    p.text = title
    p.font.size = Pt(44)
    p.font.bold = True
    p.font.color.rgb = RGBColor(255, 255, 255)  # white on purple

    # --- Content Slides ---
    for idx, item in enumerate(points, start=1):
        key_point = item.get("title", "")
        description = item.get("description", "")

        layout = prs.slide_layouts[5]  # blank layout
        slide = prs.slides.add_slide(layout)

        # Alternate background for contrast
        bg_color = BG_LIGHT if idx % 2 == 0 else RGBColor(255, 255, 255)
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = bg_color

        # Slide Title
        left, top, width, height = Inches(0.8), Inches(0.5), Inches(8), Inches(1.2)
        textbox = slide.shapes.add_textbox(left, top, width, height)
        tf = textbox.text_frame
        p = tf.add_paragraph()
        p.text = key_point
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = PRIMARY_PURPLE

        # Accent underline (visual style like website dividers)
        shape = slide.shapes.add_shape(
            1, Inches(0.8), Inches(1.6), Inches(2), Inches(0.1)  # rectangle shape
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = SECONDARY_TEAL
        shape.line.fill.background()

        # Description (bullets)
        if description:
            left, top, width, height = Inches(1), Inches(2.2), Inches(8), Inches(4)
            textbox = slide.shapes.add_textbox(left, top, width, height)
            tf = textbox.text_frame
            tf.word_wrap = True

            for line in description.split("\n"):
                if line.strip():
                    bullet = tf.add_paragraph()
                    bullet.text = line.strip()
                    bullet.font.size = Pt(22)
                    bullet.font.color.rgb = TEXT_DARK
                    bullet.level = 0

    # Save
    prs.save(filename)
    return filename