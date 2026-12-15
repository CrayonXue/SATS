#import "fig.typ": *
#set text(font: "Latin Modern Roman", size: 10pt)
#show math.equation: set text(font: "Latin Modern Math")
#set page(height: auto, margin: 0.1in)


#align(center)[
  #grid(
    columns: 3,
    align: center + horizon,
    gutter: 2em,
    [
      #place(top + left, dx: -0.5em, dy: 0em)[(a)]
      #general-control()
    ],
    [
      #place(top + left, dx: -0.5em, dy: 0em)[(b)]
      #general-control_V()
    ],
    [
      #place(top + left, dx: -0.5em, dy: 0em)[(c)]
      #general-control_V_esop()
    ]
  ) 
]

#pagebreak()
#align(center)[
  #pad(
    bottom: 1.5em,
  )[
    #grid(
      columns: (auto, auto, auto),
      align: (column, row) => center + if column == 1 { horizon } else { bottom },
      column-gutter: 1em,
      phase-data-stream(),
      text(size: 2em, fill: black)[$arrow.r.long$],
      general-control-phase(),
    )
  ]
]

#pagebreak()
#let color1 = rgb("#5ab301")
#let color2 = rgb("#b557f3")
#let color3 = rgb("#0ab0e7")

#let rowspacing = 1.0em
#let columnspacing = 2.0em
#let dx=-0.5em
#let dy=0.0em
#figure(
  grid(
  columns: 2,
  align: center+bottom,
  gutter: 3em,
  [ #place(top + left, dx: dx, dy: dy)[(a)]
    #three1(rowspacing, columnspacing)],
  [ #place(top + left, dx: dx, dy: dy)[(b)]
    #three2(rowspacing, columnspacing, color1, color2, color3)]
  ),
)
// cube

#let cube-face-opacity = 20% // Lower values make the face more transparent.

#let dx=0em
#let dy=0em
#figure(
  grid(
  columns: 5,
  align: center+horizon,
  gutter: 1.0em,

  [ #place(top + left, dx: dx, dy: dy)[(c)]
    #hypercube3d((0,7), boxes: (((6,2,7,3), color1),), show-arrows: true, fill-faces: true, face-opacity: cube-face-opacity)],
  [ #place(top + left, dx: dx, dy: dy)[(d)]
    #hypercube3d((0,6), boxes: (((2,3,6,7), color2),), show-arrows: true, fill-faces: true, face-opacity: cube-face-opacity)],
  [ #place(top + left, dx: dx, dy: dy)[(e)]
    #trans2()],
  [ #place(top + left, dx: dx, dy: dy)[(f)]
    #hypercube3d((1,3), boxes: (((2,3,6,7), color2),), show-arrows: true, fill-faces: true, face-opacity: cube-face-opacity)],
  [ #place(top + left, dx: dx, dy: dy)[(g)]
    #hypercube3d((0,7), boxes: (((6,2,7,3), color1),), show-arrows: true, fill-faces: true, face-opacity: cube-face-opacity)],
  ),
)
// #pagebreak()



#pagebreak()
#let color3 = rgb("#fbc101")
#let color2 = rgb("#fa8602")
#let color1 = rgb("#f90202")
#figure(
  align(center)[
  #grid(
    columns: 3,
    align: center + horizon,
    gutter: 5em,
    [ #place(top + left, dx: dx, dy: dy)[(a)]
      #hypercube3d((0,7),boxes: (((0,2), rgb("#fbc101")), ((3,2), rgb("#fa8602")),((3,7), rgb("#f90202"))))],
    [ #place(top + left, dx: dx, dy: dy)[(b)]
      #grm-circuit(
        rowspacing,
        columnspacing,
        color1: color1,
        color2: color2,
        color3: color3,
      )
    ],
    )]
)

