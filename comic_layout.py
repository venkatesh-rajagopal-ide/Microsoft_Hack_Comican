"""Comic Panel Layout System for ComiCan

Creates professional manga page layouts by compositing individual panels
into 2x3 grids with proper spacing, borders, and gutters.
"""

from typing import List, Tuple, Optional
from PIL import Image, ImageDraw
from config import Config


class ComicLayout:
    """Comic panel layout compositor for manga pages"""

    def __init__(self):
        """Initialize comic layout system"""
        # Default manga page dimensions
        self.panel_width = Config.COMIC_PANEL_WIDTH  # 1024
        self.panel_height = Config.COMIC_PANEL_HEIGHT  # 1024

        # Layout settings
        self.gutter_width = 20  # Space between panels
        self.page_margin = 40  # Margin around entire page
        self.border_width = 3  # Panel border thickness
        self.border_color = (0, 0, 0)  # Black borders

    def create_manga_page(
        self,
        panels: List[Image.Image],
        layout: str = "2x3"
    ) -> Image.Image:
        """
        Create a manga page from 6 panels in 2x3 grid

        Args:
            panels: List of 6 PIL Images (should be 1024x1024)
            layout: Layout type (default "2x3" for manga)

        Returns:
            Composite manga page as single PIL Image
        """
        if len(panels) != 6:
            raise ValueError(f"Expected 6 panels for 2x3 layout, got {len(panels)}")

        # Calculate page dimensions
        cols, rows = self._parse_layout(layout)

        page_width = (
            2 * self.page_margin +
            cols * self.panel_width +
            (cols - 1) * self.gutter_width
        )

        page_height = (
            2 * self.page_margin +
            rows * self.panel_height +
            (rows - 1) * self.gutter_width
        )

        # Create white background
        page = Image.new('RGB', (page_width, page_height), color='white')

        # Paste panels in 2x3 grid
        for idx, panel in enumerate(panels):
            row = idx // cols
            col = idx % cols

            # Calculate position
            x = self.page_margin + col * (self.panel_width + self.gutter_width)
            y = self.page_margin + row * (self.panel_height + self.gutter_width)

            # Resize panel if needed
            if panel.size != (self.panel_width, self.panel_height):
                panel = panel.resize(
                    (self.panel_width, self.panel_height),
                    Image.Resampling.LANCZOS
                )

            # Paste panel
            page.paste(panel, (x, y))

            # Draw border
            if self.border_width > 0:
                self._draw_panel_border(page, x, y)

        return page

    def create_horizontal_strip(
        self,
        panels: List[Image.Image],
        max_panels: int = 3
    ) -> Image.Image:
        """
        Create horizontal webcomic strip (3 panels side-by-side)

        Args:
            panels: List of PIL Images
            max_panels: Maximum panels per row (default 3)

        Returns:
            Horizontal comic strip
        """
        num_panels = min(len(panels), max_panels)

        strip_width = (
            2 * self.page_margin +
            num_panels * self.panel_width +
            (num_panels - 1) * self.gutter_width
        )

        strip_height = 2 * self.page_margin + self.panel_height

        # Create white background
        strip = Image.new('RGB', (strip_width, strip_height), color='white')

        # Paste panels horizontally
        for idx in range(num_panels):
            panel = panels[idx]

            x = self.page_margin + idx * (self.panel_width + self.gutter_width)
            y = self.page_margin

            # Resize if needed
            if panel.size != (self.panel_width, self.panel_height):
                panel = panel.resize(
                    (self.panel_width, self.panel_height),
                    Image.Resampling.LANCZOS
                )

            strip.paste(panel, (x, y))

            # Draw border
            if self.border_width > 0:
                self._draw_panel_border(strip, x, y)

        return strip

    def create_vertical_scroll(
        self,
        panels: List[Image.Image]
    ) -> Image.Image:
        """
        Create vertical webtoon-style scroll (all panels stacked)

        Args:
            panels: List of PIL Images

        Returns:
            Vertical comic scroll
        """
        num_panels = len(panels)

        scroll_width = 2 * self.page_margin + self.panel_width

        scroll_height = (
            2 * self.page_margin +
            num_panels * self.panel_height +
            (num_panels - 1) * self.gutter_width
        )

        # Create white background
        scroll = Image.new('RGB', (scroll_width, scroll_height), color='white')

        # Paste panels vertically
        for idx, panel in enumerate(panels):
            x = self.page_margin
            y = self.page_margin + idx * (self.panel_height + self.gutter_width)

            # Resize if needed
            if panel.size != (self.panel_width, self.panel_height):
                panel = panel.resize(
                    (self.panel_width, self.panel_height),
                    Image.Resampling.LANCZOS
                )

            scroll.paste(panel, (x, y))

            # Draw border
            if self.border_width > 0:
                self._draw_panel_border(scroll, x, y)

        return scroll

    def create_custom_layout(
        self,
        panels: List[Image.Image],
        grid: Tuple[int, int]
    ) -> Image.Image:
        """
        Create custom grid layout (e.g., 3x2, 4x2, etc.)

        Args:
            panels: List of PIL Images
            grid: Tuple of (columns, rows)

        Returns:
            Custom layout comic page
        """
        cols, rows = grid
        expected_panels = cols * rows

        if len(panels) != expected_panels:
            raise ValueError(
                f"Expected {expected_panels} panels for {cols}x{rows} grid, "
                f"got {len(panels)}"
            )

        page_width = (
            2 * self.page_margin +
            cols * self.panel_width +
            (cols - 1) * self.gutter_width
        )

        page_height = (
            2 * self.page_margin +
            rows * self.panel_height +
            (rows - 1) * self.gutter_width
        )

        # Create white background
        page = Image.new('RGB', (page_width, page_height), color='white')

        # Paste panels in grid
        for idx, panel in enumerate(panels):
            row = idx // cols
            col = idx % cols

            x = self.page_margin + col * (self.panel_width + self.gutter_width)
            y = self.page_margin + row * (self.panel_height + self.gutter_width)

            # Resize if needed
            if panel.size != (self.panel_width, self.panel_height):
                panel = panel.resize(
                    (self.panel_width, self.panel_height),
                    Image.Resampling.LANCZOS
                )

            page.paste(panel, (x, y))

            # Draw border
            if self.border_width > 0:
                self._draw_panel_border(page, x, y)

        return page

    def _draw_panel_border(self, image: Image.Image, x: int, y: int):
        """Draw border around a panel"""
        draw = ImageDraw.Draw(image)

        # Draw rectangle border
        draw.rectangle(
            [
                (x, y),
                (x + self.panel_width, y + self.panel_height)
            ],
            outline=self.border_color,
            width=self.border_width
        )

    def _parse_layout(self, layout: str) -> Tuple[int, int]:
        """Parse layout string into (columns, rows)"""
        if layout == "2x3":
            return (2, 3)
        elif layout == "3x2":
            return (3, 2)
        elif layout == "1x6":
            return (1, 6)
        elif layout == "6x1":
            return (6, 1)
        elif "x" in layout:
            parts = layout.split("x")
            return (int(parts[0]), int(parts[1]))
        else:
            raise ValueError(f"Invalid layout format: {layout}")

    def get_page_dimensions(self, layout: str = "2x3") -> Tuple[int, int]:
        """
        Get final page dimensions for a layout

        Args:
            layout: Layout string (e.g., "2x3")

        Returns:
            Tuple of (width, height) in pixels
        """
        cols, rows = self._parse_layout(layout)

        width = (
            2 * self.page_margin +
            cols * self.panel_width +
            (cols - 1) * self.gutter_width
        )

        height = (
            2 * self.page_margin +
            rows * self.panel_height +
            (rows - 1) * self.gutter_width
        )

        return (width, height)

    def set_style(
        self,
        gutter_width: Optional[int] = None,
        border_width: Optional[int] = None,
        border_color: Optional[Tuple[int, int, int]] = None,
        page_margin: Optional[int] = None
    ):
        """
        Customize layout style

        Args:
            gutter_width: Space between panels
            border_width: Panel border thickness
            border_color: RGB tuple for borders
            page_margin: Margin around page
        """
        if gutter_width is not None:
            self.gutter_width = gutter_width
        if border_width is not None:
            self.border_width = border_width
        if border_color is not None:
            self.border_color = border_color
        if page_margin is not None:
            self.page_margin = page_margin


# Test/demo function
if __name__ == "__main__":
    print("=" * 60)
    print("COMIC LAYOUT SYSTEM TEST")
    print("=" * 60)
    print()

    layout = ComicLayout()

    # Show default settings
    print("Default Settings:")
    print(f"  Panel size: {layout.panel_width}x{layout.panel_height}")
    print(f"  Gutter width: {layout.gutter_width}px")
    print(f"  Border width: {layout.border_width}px")
    print(f"  Page margin: {layout.page_margin}px")
    print()

    # Calculate dimensions
    print("Layout Dimensions:")
    print("-" * 60)

    layouts = ["2x3", "3x2", "1x6", "6x1"]
    for layout_name in layouts:
        width, height = layout.get_page_dimensions(layout_name)
        print(f"{layout_name} layout: {width}x{height} pixels")

    print()

    # Create test panels
    print("Creating test manga page...")
    print()

    # Create 6 colored test panels
    test_panels = []
    colors = [
        (255, 200, 200),  # Light red
        (200, 255, 200),  # Light green
        (200, 200, 255),  # Light blue
        (255, 255, 200),  # Light yellow
        (255, 200, 255),  # Light magenta
        (200, 255, 255)   # Light cyan
    ]

    for i, color in enumerate(colors):
        panel = Image.new('RGB', (1024, 1024), color=color)
        # Add panel number
        from PIL import ImageDraw, ImageFont
        draw = ImageDraw.Draw(panel)
        text = f"Panel {i+1}"
        # Use default font
        draw.text((512, 512), text, fill=(0, 0, 0), anchor='mm')
        test_panels.append(panel)

    # Create manga page
    manga_page = layout.create_manga_page(test_panels, layout="2x3")

    # Save test output
    output_path = "test_manga_page.png"
    manga_page.save(output_path)

    print(f"✅ Test manga page created: {output_path}")
    print(f"   Dimensions: {manga_page.size}")
    print()

    # Create horizontal strip
    strip = layout.create_horizontal_strip(test_panels[:3])
    strip_path = "test_comic_strip.png"
    strip.save(strip_path)

    print(f"✅ Test comic strip created: {strip_path}")
    print(f"   Dimensions: {strip.size}")
    print()

    print("=" * 60)
    print("Test complete! Check output images.")
    print("=" * 60)
