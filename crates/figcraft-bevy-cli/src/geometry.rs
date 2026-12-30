//! Placement of layers: FigCraft matrices and the boxes they cover on the page. `y` points down.

/// `[a, b, c, d, tx, ty]`: `x' = a*x + c*y + tx`, `y' = b*x + d*y + ty`.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Affine(pub [f64; 6]);

impl Affine {
    pub const IDENTITY: Self = Self([1.0, 0.0, 0.0, 1.0, 0.0, 0.0]);

    pub fn apply(&self, x: f64, y: f64) -> (f64, f64) {
        let [a, b, c, d, tx, ty] = self.0;
        (a * x + c * y + tx, b * x + d * y + ty)
    }

    /// The matrix of a child given in the space of `self`.
    pub fn then(&self, child: &Affine) -> Affine {
        let [a, b, c, d, _, _] = self.0;
        let [ca, cb, cc, cd, cx, cy] = child.0;
        let (tx, ty) = self.apply(cx, cy);
        Affine([
            a * ca + c * cb,
            b * ca + d * cb,
            a * cc + c * cd,
            b * cc + d * cd,
            tx,
            ty,
        ])
    }

    /// Without rotation and skew a box stays a box.
    pub fn is_axis_aligned(&self) -> bool {
        self.0[1].abs() < 1e-6 && self.0[2].abs() < 1e-6
    }

    /// Neither turned nor scaled.
    pub fn is_plain_move(&self) -> bool {
        let [a, _, _, d, _, _] = self.0;
        self.is_axis_aligned() && (a - 1.0).abs() < 1e-6 && (d - 1.0).abs() < 1e-6
    }

    pub fn bounds_of(&self, width: f64, height: f64) -> Bounds {
        let corners = [(0.0, 0.0), (width, 0.0), (0.0, height), (width, height)]
            .map(|(x, y)| self.apply(x, y));
        let fold = |pick: fn(f64, f64) -> f64, axis: fn(&(f64, f64)) -> f64| {
            corners.iter().map(axis).reduce(pick).unwrap_or_default()
        };
        Bounds {
            left: fold(f64::min, |c| c.0),
            top: fold(f64::min, |c| c.1),
            right: fold(f64::max, |c| c.0),
            bottom: fold(f64::max, |c| c.1),
        }
    }
}

#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct Bounds {
    pub left: f64,
    pub top: f64,
    pub right: f64,
    pub bottom: f64,
}

impl Bounds {
    pub const EVERYWHERE: Self = Self {
        left: f64::NEG_INFINITY,
        top: f64::NEG_INFINITY,
        right: f64::INFINITY,
        bottom: f64::INFINITY,
    };

    pub fn width(&self) -> f64 {
        self.right - self.left
    }

    pub fn height(&self) -> f64 {
        self.bottom - self.top
    }

    pub fn area(&self) -> f64 {
        self.width() * self.height()
    }

    pub fn short_side(&self) -> f64 {
        self.width().min(self.height())
    }

    pub fn center(&self) -> [f64; 2] {
        [
            (self.left + self.right) / 2.0,
            (self.top + self.bottom) / 2.0,
        ]
    }

    pub fn contains(&self, [x, y]: [f64; 2]) -> bool {
        (self.left..=self.right).contains(&x) && (self.top..=self.bottom).contains(&y)
    }

    /// What lies in both. A side of it is zero or less when they do not meet.
    pub fn cut_to(&self, other: &Bounds) -> Bounds {
        Bounds {
            left: self.left.max(other.left),
            top: self.top.max(other.top),
            right: self.right.min(other.right),
            bottom: self.bottom.min(other.bottom),
        }
    }

    /// Moves every edge inwards by its inset, in the order left, top, right, bottom.
    pub fn inset(&self, [left, top, right, bottom]: [f64; 4]) -> Bounds {
        Bounds {
            left: self.left + left,
            top: self.top + top,
            right: self.right - right,
            bottom: self.bottom - bottom,
        }
    }

    /// The gaps to a box inside, in the order left, top, right, bottom. Negative where it stands over the edge.
    pub fn gaps_to(&self, inner: &Bounds) -> [f64; 4] {
        [
            inner.left - self.left,
            inner.top - self.top,
            self.right - inner.right,
            self.bottom - inner.bottom,
        ]
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn child_matrix_runs_before_its_parent() {
        let quarter_turn = Affine([0.0, 1.0, -1.0, 0.0, 100.0, 50.0]);
        let child = Affine([1.0, 0.0, 0.0, 1.0, 10.0, 0.0]);
        assert_eq!(quarter_turn.then(&child).apply(0.0, 0.0), (100.0, 60.0));
        assert!(!quarter_turn.is_axis_aligned());
    }

    #[test]
    fn bounds_cover_a_turned_box() {
        let bounds = Affine([0.0, 1.0, -1.0, 0.0, 100.0, 50.0]).bounds_of(20.0, 10.0);
        assert_eq!(
            bounds,
            Bounds {
                left: 90.0,
                top: 50.0,
                right: 100.0,
                bottom: 70.0
            }
        );
    }
}
