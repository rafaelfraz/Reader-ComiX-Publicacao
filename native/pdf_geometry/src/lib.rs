#![forbid(unsafe_code)]
use pyo3::prelude::*;
use pyo3::exceptions::PyValueError;
type Rect = (f32,f32,f32,f32);
type Output = (f64,f64,f64,f64);
type Matrix = (f32,f32,f32,f32,f32,f32);

#[pyfunction]
fn transform(py: Python<'_>, boxes: Vec<Rect>, matrix: Matrix) -> PyResult<Vec<Output>> {
    let (a,b,c,d,e,f) = matrix;
    if boxes.len()>65536 || ![a,b,c,d,e,f].iter().all(|v|v.is_finite())
        || !matches!((a as i32,b as i32,c as i32,d as i32), (1,0,0,1)|(0,1,-1,0)|(-1,0,0,-1)|(0,-1,1,0))
        || ![a,b,c,d].iter().all(|v|v.abs()<=1.0 && v.fract()==0.0) {
        return Err(PyValueError::new_err("unsupported batch or rotation"));
    }
    py.allow_threads(move || boxes.into_iter().map(|(x,y,u,v)| {
        if x>u || y>v || ![x,y,u,v].iter().all(|n|n.is_finite() && n.abs()<1e8) {
            return Err(PyValueError::new_err("invalid rectangle"));
        }
        // Orthogonal PDF rotations map opposite corners to opposite corners.
        // MuPDF transforms in float32, Python subtracts endpoints in float64.
        let (l,r) = ((a*x+c*y+e) as f64,(a*u+c*v+e) as f64);
        let (t,s) = ((b*x+d*y+f) as f64,(b*u+d*v+f) as f64);
        Ok((l.min(r),t.min(s),(r-l).abs(),(s-t).abs()))
    }).collect())
}

#[pymodule]
fn _pdf_geometry(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(transform,m)?)?;
    Ok(())
}
