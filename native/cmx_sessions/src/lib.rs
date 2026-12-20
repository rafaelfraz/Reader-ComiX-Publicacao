use pyo3::prelude::*;
use pyo3::exceptions::PyRuntimeError;

#[pyclass]
#[derive(Default)]
struct Sessions {
    last: u64,
    pending: Option<u64>,
    active: Option<u64>,
    paused: bool,
}

#[pymethods]
impl Sessions {
    #[new]
    fn new() -> Self { Self::default() }

    fn begin(&mut self) -> PyResult<u64> {
        if self.pending.is_some() { return Err(PyRuntimeError::new_err("busy")); }
        self.last = self.last.checked_add(1).ok_or_else(|| PyRuntimeError::new_err("generation overflow"))?;
        self.pending = Some(self.last);
        Ok(self.last)
    }

    fn commit(&mut self, id: u64) -> bool {
        if self.pending != Some(id) { return false; }
        self.pending = None;
        self.active = Some(id);
        self.paused = false;
        true
    }

    fn abort(&mut self, id: u64) -> bool {
        if self.pending != Some(id) { return false; }
        self.pending = None;
        true
    }

    fn pause(&mut self, paused: bool) { self.paused = paused; }
    fn current(&self, id: u64) -> bool { self.active == Some(id) }
    fn runnable(&self, id: u64) -> bool {
        self.current(id) && !self.paused && self.pending.is_none()
    }
    fn close(&mut self) {
        self.active = None;
        self.pending = None;
        self.paused = false;
    }
}

// One dispatch per Qt event. Never keep a queue from a previous viewport.
#[pyfunction]
fn next_page(first: usize, last: usize, count: usize, blocked: Vec<usize>,
             prefetch: bool) -> Option<usize> {
    if first > last || last >= count { return None; }
    let excluded: std::collections::HashSet<_> = blocked.into_iter().collect();
    let visible = (first..=last).find(|i| !excluded.contains(i));
    if visible.is_some() || !prefetch { return visible; }
    if last + 1 < count && !excluded.contains(&(last + 1)) {
        return Some(last + 1);
    }
    first.checked_sub(1).filter(|i| !excluded.contains(i))
}

#[test]
fn visible_before_neighbors() {
    assert_eq!(next_page(2, 3, 5, vec![2], false), Some(3));
    assert_eq!(next_page(2, 3, 5, vec![2,3], false), None);
    assert_eq!(next_page(2, 3, 5, vec![2,3], true), Some(4));
    assert_eq!(next_page(0, 0, 1, vec![0], true), None);
}

#[pymodule]
fn _cmx_sessions(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("API", 1)?;
    m.add_function(wrap_pyfunction!(next_page, m)?)?;
    m.add_class::<Sessions>()
}

#[test]
fn rollback_and_invalidate() {
    let mut s = Sessions::new();
    let a = s.begin().unwrap();
    assert!(s.commit(a));
    let b = s.begin().unwrap();
    assert!(!s.runnable(a) && s.abort(b) && s.runnable(a));
    s.close();
    s.close();
    assert!(!s.commit(b) && !s.current(a));
}
