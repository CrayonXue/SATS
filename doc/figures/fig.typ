#import "@preview/cetz:0.4.2": canvas, draw
#import "@preview/quill:0.7.3": *
#import "@preview/physica:0.9.7": ket

#let gate-box-stroke(color) = (dash: "dashed", paint: color, thickness: 1.5pt)

#let phase-data-stream() = {
  let active = rgb("#03a2a8")
  let next-batch = rgb("#9860c4")
  let sample(value, positive: true, color: active, tint: rgb("#e8f7f7")) = box(
    width: 6.5em, inset: (x: 0.7em, y: 0.3em), radius: 0.35em,
    fill: if positive { tint } else { rgb("#f7f8f8") },
    stroke: 0.6pt + if positive { color } else { rgb("#dde1e2") },
    align(center, text(fill: black, value)),
  )
  align(center, stack(dir: ttb, spacing: 0.35em,
    // text(weight: "bold")[Data stream],
    sample($(x_1, 1)$),
    sample($(x_2, 0)$, positive: false),
    sample($(x_3, 1)$),
    text(fill: black)[$dots.v$],
    sample($(x_i, 1)$),
    sample($(x_j, 1)$, color: next-batch, tint: rgb("#f3ecf9")),
    text(fill: black)[$dots.v$],
    sample($(x_M, 1)$, color: rgb("#c58124"), tint: rgb("#fff3e2")),
  ))
}

#let general-control-phase() = {
  let batch-color = rgb("#03a2a8")
  pad(top: 1.6em, quantum-circuit(
    row-spacing: 0.2em, 
    setwire(0), 1, midstick($x_1$), midstick($x_3$), midstick($dots$), midstick($x_i$), midstick($x_j$), midstick($dots$), midstick($x_M$), 1, [\ ],
    setwire(1),
    lstick($q_1$), ctrl(5),ctrl(5),midstick($ dots $),ctrl(5, open: true),ctrl(5),midstick($ dots $),ctrl(5, open: true),1, [\ ],
    lstick($q_2$), ctrl(4, open: true),ctrl(4),midstick($ dots $),ctrl(4),ctrl(4, open: true),midstick($ dots $),ctrl(4),1, [\ ],
    lstick($q_3$), ctrl(3),ctrl(3, open: true),midstick($ dots $),ctrl(3, open: true),ctrl(3),midstick($ dots $),ctrl(3),1, [\ ],
    lstick($dots.v$), setwire(3), 1,1,midstick($ dots $),1,1,midstick($ dots $),1, [\ ],
    lstick($q_n$), ctrl(1), ctrl(1),midstick($ dots $),ctrl(1),ctrl(1, open: true),midstick($ dots $),ctrl(1, open: true),1, [\ ],
    setwire(0), 1, gate([#text[$theta$]],radius: 100%),gate([#text[$theta$]],radius: 100%),1,gate([#text[$theta$]],radius: 100%),gate([#text[$theta$]],radius: 100%),1,gate([#text[$theta$]],radius: 100%),
    annotate((1, 5), (0, 6), ((xfirst, xlast), (ytop, ybottom)) => {
      place(dx: xfirst, dy: ytop - 0.6em,
        rect(width: xlast - xfirst, height: ybottom - ytop + 2.6em,
          fill: none,
          stroke: (paint: batch-color, thickness: 1pt, dash: "dashed")))
    }, z: "above"),
    annotate((1, 5), 0, ((xfirst, xlast), y) => context {
      let label = text(fill: black, weight: "bold")[Batch 1]
      let size = measure(label)
      place(dx: (xfirst + xlast - size.width) / 2,
        dy: y - 0.9em - size.height, label)
    }, z: "above"),
    ..((5, rgb("#9860c4"), true), (7, rgb("#c58124"), false)).map(((col, color, opens-right)) =>
      annotate((col, col + 1), (0, 6), ((xfirst, xlast), (ytop, ybottom)) => {
        let edge = (paint: color, thickness: 1pt, dash: "dashed")
        let inset-left = if opens-right { 0.65em } else { 0.2em }
        place(dx: xfirst + inset-left, dy: ytop - 0.6em,
          rect(width: xlast - xfirst - inset-left - 0.2em, height: ybottom - ytop + 2.6em,
            fill: none, stroke: (top: edge, bottom: edge,
              left: if opens-right { edge }, right: if not opens-right { edge })))
      }, z: "above")),
  ))

}

#let general-control() = {
  let group = gategroup.with(stroke: (dash: "dotted", thickness: 1pt))
  let color1 = rgb("#db8c03")
  let color2 = rgb("#03a2a8")
  quantum-circuit(
    row-spacing: 0.5em, 
    column-spacing: 0.75em,
    lstick($q_1$),
    group(5, 5, label: (content: "Original")),
    // gategroup(1, 1, stroke: red + 0.8pt,padding: -5pt),
    ctrl(5,fill:color1,size: 3pt, stroke: color1),ctrl(5, open:true),midstick($ dots $),ctrl(5, open: true),ctrl(5),1, [\ ],

    lstick($q_2$), ctrl(4, open: true),ctrl(4,open:true),midstick($ dots $),ctrl(4),ctrl(4),1, [\ ],

    lstick($q_3$), ctrl(3, open: true),ctrl(3),midstick($ dots $),ctrl(3),ctrl(3),1, [\ ],

    lstick($dots.v$), setwire(3), 1,1,midstick($ dots $),1, [\ ],

    lstick($q_n$), 
    // gategroup(1, 1, x:4,stroke: blue + 0.8pt,padding: -5pt),
    ctrl(1), ctrl(1),midstick($ dots $),ctrl(1, open: true,size: 3pt, stroke: color2),ctrl(1),1, [\ ],

    lstick($s$),setwire(4),  gate([#text[$U$]]),gate([#text[$U$]]),1,gate([#text[$U$]]),gate([#text[$U$]])
  )
}

#let general-control_V() = {
  let group = gategroup.with(stroke: (dash: "dotted", thickness: 1pt))
  let color1 = rgb("#db8c03")
  let color2 = rgb("#03a2a8")
  let color3 = rgb("#c671ff")
  let color4 = rgb("#02800d")
  quantum-circuit(
    row-spacing: 0.5em, 
    column-spacing: 0.75em,
    lstick($q_1$), 
    mqgate(n:5,$V$), 
    group(5, 5, label: (content: "Transformed")), 
    // gategroup(1, 1, stroke: red + 0.8pt,padding: -5pt),
    gategroup(1, 2, x:5,stroke: (paint: color3, thickness: 0.8pt, dash: "dashed"),fill: color3.transparentize(85%), padding: -5pt),
    ctrl(5,open: true,size: 3pt, stroke: color1),ctrl(5,open:true),midstick($ dots $),ctrl(5,open:true), ctrl(5),
    mqgate(n:5,$V^dagger$),1, [\ ],
    
    lstick($q_2$), 
    1,ctrl(4, open: true),ctrl(4,open:true),midstick($ dots $),ctrl(4), ctrl(4),1, [\ ],

    lstick($q_3$), 
    gategroup(1, 2, x:2,stroke: (paint: color4, thickness: 0.8pt, dash: "dashed"),fill: color4.transparentize(85%), padding: -5pt),
    1,ctrl(3, open: true),ctrl(3),midstick($ dots $),ctrl(3),ctrl(3),1, [\ ],

    lstick($dots.v$), setwire(3), 3,midstick($ dots $),1, [\ ],

    lstick($q_n$), 
    // gategroup(1, 1, x:5,stroke: blue + 0.8pt,padding: -5pt),
    1,ctrl(1), ctrl(1),midstick($ dots $),ctrl(1,size: 3pt, stroke: color2,fill: color2),ctrl(1),1, [\ ],

    lstick($s$),setwire(4), 1, gate([#text[$U$]]),gate([#text[$U$]]),1,gate([#text[$U$]]),gate([#text[$U$]])
  )
}

#let general-control_V_esop() = {
  let group = gategroup.with(stroke: (dash: "dotted", thickness: 1pt))
  let color3 = rgb("#c671ff")
  let color4 = rgb("#02800d")
  quantum-circuit(
    row-spacing: 0.5em, 
    column-spacing: 0.75em,
    lstick($q_1$), 
    mqgate(n:5,$V$), 
    group(5, 3, label: (content: "ESOP minimized")), 
    gategroup(1, 1, x:4,stroke: (paint: color3, thickness: 0.8pt, dash: "dashed"),fill: color3.transparentize(85%), padding: -5pt),
    ctrl(5, open: true),midstick($ dots $),1,mqgate(n:5,$V^dagger$),1, [\ ],

    lstick($q_2$), 1,ctrl(4, open: true),midstick($ dots $),ctrl(4),1, [\ ],

    lstick($q_3$), 
    gategroup(1, 1, x:2,stroke: (paint: color4, thickness: 0.8pt, dash: "dashed"),fill: color4.transparentize(85%), padding: -5pt),
    1,1,midstick($ dots $),ctrl(3),1, [\ ],

    lstick($dots.v$), setwire(3), 2,midstick($ dots $),1, [\ ],

    lstick($q_n$), 
    1,ctrl(1), midstick($ dots $),ctrl(1),1, [\ ],

    lstick($s$),setwire(4), 1, gate([#text[$U$]]),1,gate([#text[$U$]])
  )
}

#let hypercube3d(l, boxes: (), show-arrows: false, fill-faces: false, face-opacity: 20%) = {
  align(center)[
    #canvas({
      import draw: *
      let length = 2
      let v000 = (0, 0)
      let v001 = (length, 0)
      let v010 = (0, length)
      let v011 = (length, length)

      let v100 = (length/2, length/2)
      let v101 = (3*length/2, length/2)
      let v110 = (length/2, 3*length/2)
      let v111 = (3*length/2, 3*length/2)

      let nodes = (v000, v001, v010, v011, v100, v101, v110, v111)

      // Fill the exact face behind the edges, arrows, and vertices.
      if fill-faces {
        for b in boxes {
          if b.at(0).len() >= 3 {
            let points = b.at(0).map(idx => nodes.at(idx))
            let cx = points.fold(0, (sum, p) => sum + p.at(0)) / points.len()
            let cy = points.fold(0, (sum, p) => sum + p.at(1)) / points.len()
            let perimeter = points.sorted(key: p => calc.atan2(p.at(1) - cy, p.at(0) - cx))
            line(..perimeter, close: true, stroke: none, fill: b.at(1).transparentize(100% - face-opacity))
          }
        }
      }

      // Draw edges (Moved to back so arrows render over them)
      line(v000, v001, v011, v010, close: true)
      line(v100, v101, v111, v110, close: true)
      line(v000, v100)
      line(v001, v101)
      line(v010, v110)
      line(v011, v111)

      // Draw boxes and arrows
      for b in boxes {
        let pts = b.at(0)
        let color = b.at(1)
        if pts.len() == 2 {
          let n1 = nodes.at(pts.at(0))
          let n2 = nodes.at(pts.at(1))
          let dx = n2.at(0) - n1.at(0)
          let dy = n2.at(1) - n1.at(1)
          let len = calc.sqrt(dx*dx + dy*dy)
          if len > 0 {
            let nx = -dy / len
            let ny = dx / len
            let ux = dx / len
            let uy = dy / len
            let w = 0.20
            let p1 = (n1.at(0) - ux*w + nx*w, n1.at(1) - uy*w + ny*w)
            let p2 = (n2.at(0) + ux*w + nx*w, n2.at(1) + uy*w + ny*w)
            let p3 = (n2.at(0) + ux*w - nx*w, n2.at(1) + uy*w - ny*w)
            let p4 = (n1.at(0) - ux*w - nx*w, n1.at(1) - uy*w - ny*w)
            line(p1, p2, p3, p4, close: true, stroke: (dash: "dashed", paint: color, thickness: 1.5pt))
            
            if show-arrows {
              let p_start = (n1.at(0) + ux*0.15, n1.at(1) + uy*0.15)
              let p_end = (n2.at(0) - ux*0.15, n2.at(1) - uy*0.15)
              line(p_start, p_end, mark: (start: ">", end: ">", fill: color), stroke: (paint: color, thickness: 1.5pt))
            }
          }
        } else if pts.len() >= 3 {
          let n_pts = pts.map(idx => nodes.at(idx))
          let cx = n_pts.fold(0, (sum, p) => sum + p.at(0)) / pts.len()
          let cy = n_pts.fold(0, (sum, p) => sum + p.at(1)) / pts.len()
          
          let sorted_pts = n_pts.map(p => {
            let dx = p.at(0) - cx
            let dy = p.at(1) - cy
            (p, calc.atan2(dy, dx))
          }).sorted(key: x => x.at(1)).map(x => x.at(0))
          
          let avg_dist = sorted_pts.fold(0, (sum, p) => {
            let dx = p.at(0) - cx
            let dy = p.at(1) - cy
            sum + calc.sqrt(dx*dx + dy*dy)
          }) / sorted_pts.len()
          let k = if avg_dist > 0 { 1 + 0.28 / avg_dist } else { 1 }

          let expanded = sorted_pts.map(p => {
            let dx = p.at(0) - cx
            let dy = p.at(1) - cy
            (cx + dx * k, cy + dy * k)
          })
          if not fill-faces {
            line(..expanded, close: true, stroke: (dash: "dashed", paint: color, thickness: 1.5pt))
          }

          if show-arrows and pts.len() == 4 {
            for (idx1, idx2) in ((0, 2), (1, 3)) {
              let n1 = nodes.at(pts.at(idx1))
              let n2 = nodes.at(pts.at(idx2))
              let dx = n2.at(0) - n1.at(0)
              let dy = n2.at(1) - n1.at(1)
              let len = calc.sqrt(dx*dx + dy*dy)
              if len > 0 {
                let ux = dx / len
                let uy = dy / len
                let p_start = (n1.at(0) + ux*0.15, n1.at(1) + uy*0.15)
                let p_end = (n2.at(0) - ux*0.15, n2.at(1) - uy*0.15)
                line(p_start, p_end, mark: (start: ">", end: ">", fill: color), stroke: (paint: color, thickness: 1.5pt))
              }
            }
          }
        }
      }

      // Nodes
      for (i, v) in nodes.enumerate() {
        if i in l {
          circle(v, radius: 0.12, fill: red, stroke: none)
        } else {
          circle(v, radius: 0.1, fill: black)
        }
      }

      // Labels
      content((rel: (-0.1*length, -0.18*length), to: v000), [$000$])
      content((rel: ( 0.1*length, -0.18*length), to: v001), [$100$])
      content((rel: (-0.1*length,  0.2*length), to: v010), [$010$])
      content((rel: ( 0.25*length, -0.1*length), to: v011), [$110$])

      content((rel: (-0.2*length,  0.1*length), to: v100), [$001$])
      content((rel: ( 0.1*length, -0.15*length), to: v101), [$101$])
      content((rel: (-0.1*length,  0.185*length), to: v110), [$011$])
      content((rel: ( 0.1*length,  0.185*length), to: v111), [$111$])
    })
  ]
}

#let three1(rowspacing,columnspacing) = {
  quantum-circuit(
        row-spacing: rowspacing, 
        column-spacing: columnspacing,
        lstick($q_1$), ctrl(3,open: true),1,ctrl(3), 1,rstick($q_1$),[\ ],
        lstick($q_2$), ctrl(2, open: true), 1,ctrl(2), 1,rstick($q_2$),[\ ],
        lstick($q_3$), ctrl(1, open: true), 1,ctrl(1), 1,rstick($q_3$),[\ ],
        setwire(0), 1, gate([#text[$theta$]],radius: 100%),1,gate([#text[$theta$]],radius: 100%)
      )
}

#let three2(rowspacing,columnspacing,color1,color2,color3) = { 
  quantum-circuit(
  row-spacing:rowspacing, 
  column-spacing: columnspacing,
  let textsize = 10pt,
  let padding = -0.5em,
  lstick($q_1$), targ(stroke:color1,label: (content: text($q_1 xor q_2$,size: textsize), pos: top + right, dx: 0.2em, dy: -0.1em)), 2, ctrl(3,open: true),1,targ(stroke:color1), rstick($q_1$),[\ ],

  lstick($q_2$), ctrl(-1, fill:color1,wire-stroke: color1,stroke: color1), ctrl(1,fill: color2,wire-stroke: color2), 2, ctrl(1,fill: color2,wire-stroke: color2),ctrl(-1, fill:color1,wire-stroke: color1,stroke: color1), rstick($q_2$),[\ ],

  lstick($q_3$), 1, targ(stroke: color2,label: (content: text($q_2 xor q_3$,size: textsize), pos: top + right, dx: 0.2em, dy: -0.1em)),1,ctrl(1, open: true),targ(stroke: color2,),1, rstick($q_3$),[\ ],

  setwire(0), 1, 1,2,gate([#text[$theta$]],radius: 100%,label: (content: text($e^(i theta (overline(q_1 xor q_2)(overline(q_2 xor q_3)))$,size: textsize), pos: top + right, dx: 1em, dy: 1em)),

  gategroup(3, 1, x: 4, y: 0, padding: padding, stroke: gate-box-stroke(color3)),

)
}

#let grm-circuit(rowspacing, columnspacing, color1:none, color2:none, color3:none) = {
 quantum-circuit(
        row-spacing: rowspacing, 
        column-spacing: columnspacing,
        lstick($q_1$), ctrl(3),  1, ctrl(3, open: true), 1,ctrl(3, open: true),1,ctrl(3),rstick($q_1$), [\ ],
        lstick($q_2$), ctrl(2),  ctrl(2), 1, 1,1,ctrl(2),  ctrl(2),rstick($q_2$), [\ ],
        lstick($q_3$), 1,  ctrl(1, open: true), ctrl(1, open: true), 1,ctrl(1, open: true), ctrl(1, open: true), 1, rstick($q_3$), [\ ],
        lstick($ket(0)$), targ(),  targ(), targ(), gate($P (theta)$), targ(),targ(),targ(),
        // gategroup(4, 1, x: 1, y: 0, padding: -0.5em, stroke: gate-box-stroke(color1)),
        // gategroup(3, 1, x: 2, y: 1, padding: -0.5em, stroke: gate-box-stroke(color2)),
        // gategroup(4, 1, x: 3, y: 0, padding: -0.3em, stroke: gate-box-stroke(color3)),
        if color1 != none {
          gategroup(2, 1, x: 1, y: 0, padding: -0.5em, stroke: gate-box-stroke(color1))},
        if color1 != none {
          gategroup(2, 1, x: 2, y: 1, padding: -0.5em, stroke: gate-box-stroke(color2))},
        if color3 != none {
          gategroup(3, 1, x: 3, y: 0, padding: -0.3em, stroke: gate-box-stroke(color3))},
      )
}

#let trans2() = {
  hypercube3d((0,2), boxes: (((2,0), rgb("#0ab0e7")),), show-arrows: false)
}
