"""Speech Bubble Overlay System for ComiCan Comic Generator

Adds comic-style speech bubbles with dialogue to manga panels.
"""

from typing import List, Dict, Tuple, Optional
from PIL import Image, ImageDraw, ImageFont
import textwrap


class SpeechBubbleOverlay:
    """Add speech bubbles with dialogue to comic panels"""

    def __init__(self):
        """Initialize speech bubble system"""
        # Bubble styling
        self.bubble_color = (255, 255, 255)  # White
        self.bubble_border = (0, 0, 0)  # Black
        self.border_width = 3
        self.text_color = (0, 0, 0)  # Black text

        # Padding and sizing
        self.padding = 15  # Inside bubble
        self.margin = 30  # From panel edges
        self.max_width_ratio = 0.7  # Max 70% of panel width

        # Font settings (using default PIL font for now)
        self.font_size = 24
        self.line_spacing = 8

        # Try to load a better font if available
        try:
            self.font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", self.font_size)
            self.name_font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", self.font_size - 4)
        except:
            # Fallback to default
            self.font = ImageFont.load_default()
            self.name_font = ImageFont.load_default()

    def add_dialogue_to_panel(
        self,
        panel: Image.Image,
        dialogue: str,
        character_name: Optional[str] = None,
        position: str = "top"
    ) -> Image.Image:
        """
        Add speech bubble with dialogue to a panel

        Args:
            panel: PIL Image of the comic panel
            dialogue: Text to display in bubble
            character_name: Optional character name to show
            position: "top", "middle", or "bottom"

        Returns:
            Panel with speech bubble overlay
        """
        # Create a copy to avoid modifying original
        panel_copy = panel.copy()
        draw = ImageDraw.Draw(panel_copy)

        # Wrap text to fit in bubble
        max_width = int(panel.width * self.max_width_ratio)
        wrapped_text = self._wrap_text(dialogue, max_width)

        # Calculate bubble dimensions
        bubble_width, bubble_height = self._calculate_bubble_size(
            wrapped_text,
            character_name
        )

        # Calculate bubble position
        x, y = self._calculate_position(
            panel.width,
            panel.height,
            bubble_width,
            bubble_height,
            position
        )

        # Draw bubble
        self._draw_bubble(draw, x, y, bubble_width, bubble_height)

        # Draw character name if provided
        text_y = y + self.padding
        if character_name:
            text_y = self._draw_character_name(
                draw, x, text_y, bubble_width, character_name
            )
            text_y += self.line_spacing

        # Draw dialogue text
        self._draw_text(draw, x, text_y, bubble_width, wrapped_text)

        return panel_copy

    def add_multiple_bubbles(
        self,
        panel: Image.Image,
        dialogues: List[Dict]
    ) -> Image.Image:
        """
        Add multiple speech bubbles to a panel

        Args:
            panel: PIL Image of the comic panel
            dialogues: List of dialogue dicts with keys:
                - text: Dialogue text
                - character: Character name (optional)
                - position: "top", "middle", "bottom" (optional)

        Returns:
            Panel with multiple speech bubbles
        """
        panel_copy = panel.copy()

        for dialogue_data in dialogues:
            text = dialogue_data.get("text", "")
            character = dialogue_data.get("character")
            position = dialogue_data.get("position", "top")

            if text:
                panel_copy = self.add_dialogue_to_panel(
                    panel_copy,
                    text,
                    character,
                    position
                )

        return panel_copy

    def _wrap_text(self, text: str, max_width: int) -> List[str]:
        """Wrap text to fit within max width"""
        # Estimate characters per line (rough approximation)
        avg_char_width = self.font_size * 0.6
        chars_per_line = int(max_width / avg_char_width)

        # Wrap text
        wrapper = textwrap.TextWrapper(
            width=chars_per_line,
            break_long_words=False,
            break_on_hyphens=False
        )

        return wrapper.wrap(text)

    def _calculate_bubble_size(
        self,
        wrapped_lines: List[str],
        character_name: Optional[str]
    ) -> Tuple[int, int]:
        """Calculate required bubble dimensions"""
        # Calculate text dimensions
        max_line_width = 0
        for line in wrapped_lines:
            bbox = self.font.getbbox(line)
            line_width = bbox[2] - bbox[0]
            max_line_width = max(max_line_width, line_width)

        # Check character name width
        if character_name:
            name_bbox = self.name_font.getbbox(character_name.upper())
            name_width = name_bbox[2] - name_bbox[0]
            max_line_width = max(max_line_width, name_width)

        # Calculate bubble size with padding
        bubble_width = max_line_width + (2 * self.padding)

        # Calculate height
        line_height = self.font_size + self.line_spacing
        text_height = len(wrapped_lines) * line_height

        if character_name:
            text_height += self.font_size + self.line_spacing  # Name height

        bubble_height = text_height + (2 * self.padding)

        return (int(bubble_width), int(bubble_height))

    def _calculate_position(
        self,
        panel_width: int,
        panel_height: int,
        bubble_width: int,
        bubble_height: int,
        position: str
    ) -> Tuple[int, int]:
        """Calculate bubble position on panel"""
        # Center horizontally
        x = (panel_width - bubble_width) // 2

        # Position vertically
        if position == "top":
            y = self.margin
        elif position == "bottom":
            y = panel_height - bubble_height - self.margin
        else:  # middle
            y = (panel_height - bubble_height) // 2

        return (x, y)

    def _draw_bubble(
        self,
        draw: ImageDraw.Draw,
        x: int,
        y: int,
        width: int,
        height: int
    ):
        """Draw speech bubble shape"""
        # Draw white rectangle with black border
        draw.rectangle(
            [x, y, x + width, y + height],
            fill=self.bubble_color,
            outline=self.bubble_border,
            width=self.border_width
        )

        # Optional: Add rounded corners in future
        # For now, simple rectangle

    def _draw_character_name(
        self,
        draw: ImageDraw.Draw,
        x: int,
        y: int,
        bubble_width: int,
        character_name: str
    ) -> int:
        """Draw character name at top of bubble"""
        name_text = character_name.upper()

        # Get text dimensions
        bbox = self.name_font.getbbox(name_text)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        # Center name in bubble
        text_x = x + (bubble_width - text_width) // 2

        # Draw name in bold (simulate by drawing multiple times)
        for offset in [(0, 0), (1, 0), (0, 1), (1, 1)]:
            draw.text(
                (text_x + offset[0], y + offset[1]),
                name_text,
                fill=self.text_color,
                font=self.name_font
            )

        return y + text_height

    def _draw_text(
        self,
        draw: ImageDraw.Draw,
        x: int,
        y: int,
        bubble_width: int,
        wrapped_lines: List[str]
    ):
        """Draw wrapped dialogue text"""
        line_height = self.font_size + self.line_spacing

        for i, line in enumerate(wrapped_lines):
            # Get line dimensions for centering
            bbox = self.font.getbbox(line)
            text_width = bbox[2] - bbox[0]

            # Center line in bubble
            text_x = x + (bubble_width - text_width) // 2
            text_y = y + (i * line_height)

            # Draw text
            draw.text(
                (text_x, text_y),
                line,
                fill=self.text_color,
                font=self.font
            )


# Test/demo function
if __name__ == "__main__":
    print("=" * 60)
    print("SPEECH BUBBLE OVERLAY TEST")
    print("=" * 60)
    print()

    # Create test panel
    panel = Image.new('RGB', (1024, 1024), color=(200, 220, 255))

    # Add title to panel
    draw = ImageDraw.Draw(panel)
    draw.text((512, 50), "Test Comic Panel", fill=(0, 0, 0), anchor='mt')

    # Initialize bubble system
    bubble_overlay = SpeechBubbleOverlay()

    # Test 1: Single bubble with character name
    print("Test 1: Single bubble with character name")
    panel_with_bubble = bubble_overlay.add_dialogue_to_panel(
        panel,
        dialogue="Welcome to ComiCan! This is a test of the speech bubble system.",
        character_name="Narrator",
        position="top"
    )

    panel_with_bubble.save("test_bubble_single.png")
    print("✅ Saved: test_bubble_single.png")
    print()

    # Test 2: Multiple bubbles
    print("Test 2: Multiple bubbles")
    dialogues = [
        {
            "text": "Hello! I'm testing the speech bubble system!",
            "character": "Character 1",
            "position": "top"
        },
        {
            "text": "This looks amazing! The bubbles work great!",
            "character": "Character 2",
            "position": "bottom"
        }
    ]

    panel_multi = bubble_overlay.add_multiple_bubbles(panel.copy(), dialogues)
    panel_multi.save("test_bubble_multiple.png")
    print("✅ Saved: test_bubble_multiple.png")
    print()

    # Test 3: Long text wrapping
    print("Test 3: Long text wrapping")
    long_text = (
        "This is a much longer piece of dialogue that will need to wrap "
        "across multiple lines to fit properly in the speech bubble without "
        "going outside the panel boundaries."
    )

    panel_long = bubble_overlay.add_dialogue_to_panel(
        panel.copy(),
        dialogue=long_text,
        character_name="Wizard",
        position="middle"
    )

    panel_long.save("test_bubble_long.png")
    print("✅ Saved: test_bubble_long.png")
    print()

    print("=" * 60)
    print("Test complete! Check output images.")
    print("=" * 60)
