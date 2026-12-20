//! Iconos de los botones de la miniatura, dibujados en memoria.

use windows::Win32::UI::WindowsAndMessaging::{CreateIcon, HICON};

const SIDE: i32 = 32;

#[derive(Clone, Copy)]
pub enum Glyph {
    Play,
    Pause,
    Previous,
    Next,
}

fn filled(glyph: Glyph, x: i32, y: i32) -> bool {
    let tall = (7..25).contains(&y);
    let from_middle = (y - 16).abs();
    // Triángulo que apunta a la derecha, con su base en `left`.
    let right =
        |left: i32, width: i32| tall && x >= left && x < left + width - from_middle * width / 9;
    let left =
        |right: i32, width: i32| tall && x <= right && x > right - width + from_middle * width / 9;
    match glyph {
        Glyph::Play => right(10, 15),
        Glyph::Pause => tall && ((9..14).contains(&x) || (18..23).contains(&x)),
        Glyph::Previous => (tall && (7..10).contains(&x)) || left(24, 14),
        Glyph::Next => (tall && (22..25).contains(&x)) || right(8, 14),
    }
}

pub fn icon(glyph: Glyph) -> HICON {
    let mut colour = Vec::with_capacity((SIDE * SIDE * 4) as usize);
    for y in 0..SIDE {
        for x in 0..SIDE {
            let value = if filled(glyph, x, y) { 255 } else { 0 };
            colour.extend([value; 4]);
        }
    }
    let mask = vec![0u8; (SIDE * SIDE / 8) as usize];
    // SAFETY: los búferes tienen el tamaño de un icono de 32x32 y 32 bits.
    unsafe { CreateIcon(None, SIDE, SIDE, 1, 32, mask.as_ptr(), colour.as_ptr()) }
        .unwrap_or_default()
}
