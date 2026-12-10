# Decisions

One line each: date, task, decision, why. Append only.

- 2026-12-09 setup: one task per pi session, handoff through `.ai/handoff.md`: keeps each session's context small and the state on disk.
- 2026-12-09 T01: vendored three@0.187.0 (build/ + examples/jsm -> vendor/three/, tarball deleted); import map maps three/addons/ to ./vendor/three/examples/jsm/.
- 2026-12-09 T01: slab top at y=0, bottom y=-300 (SLAB in src/island.js); keeps later ground placement simple.
- 2026-12-09 T01: hero camera dist 5900 at 38 deg FOV; 5200 left one corner off-frame (islandOnScreen 0.875).
- 2026-12-09 T01: runway-landing view placeholder t=40 until T11 sets the touchdown time.
- 2026-12-09 T01: bgMeanLum via gl.readPixels border strips every 30 frames (cheap, honest readback); islandOnScreen projects the 8 slab corners.
- 2026-12-09 T02: HERO_DIST 5900 -> 6400; at orbit azimuths between the 45-deg samples (e.g. orbitpos 0.06) corner 7 fell 0.02 NDC below the frame at 5900.
- 2026-12-09 T02: orbit-sunset review view moved to orbitpos 0.06; 0.375 puts both cut faces away from the fixed sun (backlit, unreadable strata).
- 2026-12-09 T02: sunset hemisphere fill raised to intensity 4 (cool 0x6f7fa6): at 7-deg sun + AgX toe the top face read pure black; T03 replaces this with a PMREM sky environment.
- 2026-12-09 T02: canvas strata/turf colours are sRGB-encoded albedos (~2x the linear target); three converts them to linear, first pass was ~10x too dark.
- 2026-12-09 T02: bgMeanLum now read back right after renderer.render in the same frame; the old pre-render readPixels always returned 0 (no preserveDrawingBuffer).

## T03 (sunset/day lighting)
- Sun azimuth 38 deg for BOTH states (unchanged from T02) so orbit-sunset framing stays valid; sunset el 6 deg, day el 60 deg (inside acceptance ranges 3-12 / >=45).
- Environment = PMREM baked once per state from the vendored Sky addon (cloudCoverage 0, sun disc off); scene.background stays the dark gradient. Crossfade swaps the env map at the midpoint (k>=0.5) and lerps sun/hemi/exposure over 2 s.
- Replaced the T02 hemi intensity-4 placeholder with PMREM-driven ambient + a modest cool hemi (sunset 0.7, day 0.45); scene.environmentIntensity per state (0.5/0.45) keeps the direct sun leading so surfaces keep direction and the strata stop washing out.
- Shadow camera is fitted per state by projecting the 8 slab corners onto the light's right/up axes (+60 m margin), 4096 map, recomputed every frame during a fade. Verified with a 120 m test pillar: crisp ~1.1 km shadow at sunset, short crisp shadow by day, no acne.
- Light state applies instantly on load (no fade from sunset when light=day) so paused=1 screenshots are deterministic; runtime set() fades.
- T04: camera near/far changed 1/20000 -> 30/16000 and pavement layer gaps set to ~0.25 m
  (grass .30 road .55 apron .80 twy 1.05 rwy 1.30 stains 1.55 rubber 1.8): with near=1 the
  depth buffer only resolves ~2.4 m at hero distance, so thin layer offsets z-fight/lose.
- T04: airport scheme = two parallel E-W runways 1280 m apart, a parallel taxiway each side of
  the central terminal/apron block, end connectors, 4 rapid exits per runway, 16 gate stands on
  two piers + 6 remote stands; all coordinates in src/layout.js (contract for T05-T13).
- T04: apron and runway camera poses reframed (apron looks east along the pier line from the
  west apron end; runway looks down the 09L axis). T06/T11 refine again.
- T04: marked done on the stated criteria (top + hero-day show the layout, counts met) even
  though runways look pale at grazing sunset angles (Fresnel sheen off the env map) - that is a
  T17 material/light item, not a T04 surface-coverage item.
- T05: runway designator digits use the pavement-text convention (digit tops face the direction of travel, digits side-by-side across the runway, first digit on the pilot's left, L/R bar beyond the first digit) - matches road-marking reading rules and ICAO approach readability.
- T05: taxiway centrelines widened to 0.55 m (real 0.2 m vanishes under mipmaps at diorama map distance); yellow decals at y=1.60 sit ABOVE runway pavement (1.30) on purpose so hold marks at rapid exits stay visible.
- T05: decal canvases split into <=8192 px tiles (runway 2 segments, taxiway 2x2) after a WebGL shader-validation error from oversized textures.
- T05: decal canvases need flipY=false (canvas row 0 = world Z1 vs plane v=1 at -z edge); without it every
  decal was mirror-imaged about the tile centre and the taxiway markings landed off the pavement.
- T05: yellow taxiway strokes widened 0.55 -> 0.9 m (map-distance legibility); hold-mark assembly moved
  fully onto the taxiway side of the runway edge (solid pair closest to runway); mandatory signs face the
  taxiway approach side (yaw flipped); sign text auto-shrinks to fit the board.
- T07: moved contact-stand noses 20 m off the pier face (layout.js pierStands) so articulated bridges span ~27 m (brief 20-40 m); added standDoorPoint() for T08 docking.
- T07: shortened FS-1 spur to end at the fire station's south face (was running through the footprint).
- T07: tower cam moved into the cab (560,79,10) looking WSW; aim still needs a tweak (hall roof cuts the frame).
- T07 finish: tower cam moved from inside-the-cab (560,79,10) to an elevated
  three-quarter overview (1750,520,1150 -> aim -250,0,-180, fov 55): the cab
  view had the 28 m hall roof cutting across the frame and showed only part of
  the field; the overview shows every support building recognisably (T07
  done-when) and doubles as a review view. apply() now sets camera.fov per
  named view (tower 55, all others 38) to avoid fov leaking between views.
- T08: chose procedural Lathe/Extrude aircraft over downloaded models (cheap, mergeable, invented liveries); right-side title canvas transform set to transform(0,-1,-1,0,0,0) after rotate(pi/2) rendered mirrored - still unverified visually, left in handoff.
- T08 title fix: used side-dependent canvas transforms (right (0,-1,-1,0), left (0,1,1,0)) plus a
  length-axis squash scale(2piR/L,1) instead of hunting for a single transform; verified both flanks
  visually with free-cam probes before ticking T08.
- T09: vehicles sit exactly on the rendered paint layer (surfaceHeightAt: twy 1.05 > apron 0.8 > road 0.55 > grass 0.3); moving vehicles ramp ride height over 3 m at surface changes instead of popping.
- T09: __diag.overlaps uses an OBB SAT with -0.25 m tolerance (paint-layer slivers ignored); moving vehicles are excluded from maxGroundGapM (they ride ramps, not a fixed surface).
- T09: GSE around aircraft: belt loader a=8 left (a=6 turboprop), catering a=6 RIGHT (jet bridge docks forward-left), fuel aligned with the aircraft axis (NOT faceAircraft: rotating it 90 deg puts its 8.2 m length across the hstab clearance) at a=wingTE+6, laterally pushed to hstab.half+2.6 when the length would reach the hstab box; only jumbo/wide/narrow; cart trains staged behind the tail on the centreline.
- T09: the overlaps=845 blocker was NaN mover OBBs: makePath iterated `i < n-1` for open paths and dropped the last point, so 2-point ping-pong loops had total=0 -> s = s % 0 = NaN -> SAT 'overlaps' everything. Fix: iterate all n points (endpoints pushed verbatim on open paths). Lesson: NaN in an OBB silently passes every SAT projection test.

## T10 (operations: taxi and pushback)
- Pushback at contact gate BE4 with the ORIGINAL placed group animated directly (cycle ends where it
  starts -> seamless loop) instead of a clone: avoids double-aircraft-at-a-stand and keeps the stand
  occupied/empty story consistent. A remote-stand pushback was rejected: remote GSE sits on the tail
  (north) side, i.e. right in the pushback path.
- Refactor jet bridges to per-gate pivots (buildings.js) so the BE4 bridge can swing back during
  pushback: a merged docked bridge hovering over an empty apron would read as a defect; a swung-back
  bridge at floor height is what real airports show. Cost ~+45 draw calls (limit 900).
- Taxiing aircraft are deliberately excluded from the overlap model (per T09 handoff); routes avoid
  gate GSE clusters; the apron-service-road crossing at z=-432 is accepted.
- Cycle design: pb 600 s (pushback/taxi-out/hold/hairpin/return/reposition - no pops at all), three
  480 s taxi cycles phased 120/240/360 s so movingAircraft >= 3 most of the time; the remote-stand
  cycle ping-pongs (no pop). Pop-in/out points chosen far from hero/apron camera focus.
- T10: PB turnaround + return merged into one continuous 230 s path phase (draft had two phases
  sharing one arc range); turnaround may touch the RE-N4 grass shoulder ~20 m for ~8 s (no turnpad
  exists; invisible at review distance). Cycle B path simplified to AP-N3/TWY-A centrelines.
- T10: makePath fillets now also cap the tangent distance d = r/tan(ang/2) at 0.35*seg (and shrink the
  radius accordingly): the uncapped version made gentle corners detour hundreds of metres (path total
  9403 m instead of 2416 m). Same fix should be back-ported to vehicles.js if its loops ever misbehave.
- T10: PB path endpoints use the actual BE4 rec pose (-29,-307.5), not the handoff's (-28,-309), so the
  560 s "parked" pose and the 0 s pushback pose are the same point (seamless loop, 0 m pop).
- T10: accepted the instantaneous 180 deg heading flip at t=30 (pushback release -> taxi-out): real
  pushbacks turn the aircraft around under tow or via a towless turn; modelling that was out of scope
  and the flip happens away from camera focus.
- T11: takeoff uses an INTERSECTION departure via RE-N1 (roll starts x=-1290 eastbound, ~2650 m of
  runway) instead of back-taxiing to the 09L threshold for a full-length roll: avoids a 180 deg turn on
  the runway and keeps the roll clear of the landing rollout in time (phased 240 s apart).
- T11: touchdown smoke puffs are pinned at the TD point (they do not follow the gear) - physically right
  and reads well; boosted size/opacity after first review pass showed them too faint.
- T11: runway camera reframed to a low diagonal on the 09L TDZ (-1330,22,-730 -> -1140,2,-636) and
  views.json runway-landing t set to 28.5 (0.2 s after touchdown, smoke visible). Editing tools/views.json
  is in T11 scope ("set the runway-landing view's t to a moment near touchdown").
- T11: flight-clone opacity must be a PURE function of the phase tc: paused=1&t= runs update() exactly
  once, so any ramp that assumes earlier phases was executed (takeoff invisible at t=272).
- T12: `outsideIsland` computed in main.js over vehicles/landside/aircraft/traffic ground positions, exempting in-air flights (y>3) per project.md acceptance 9.
- T12: rail is an elevated viaduct (deckTop 7 m) with the x=700 road passing under; underground station for T13 is separate from it.
- T12: hotel window texel scale fixed at ~2 m x 3 m windows (40 m x 45 m per tile); end-face stretch accepted as cosmetic.
- T13: underground rail station is a separate exhibit inside the +z cut recess; the T12 viaduct (RAIL.z=225)
  is NOT extended down into it - too much surgery for the payoff, and the recess already reads as a line
  continuing into the soil via portal tubes. Reasoning: done-when only asks for a station with a train.
- T13: terminal/tower foundations shown as exhibit pile groups inside the recess (x=-640 / x=480), not
  physically under the real terminal/tower (900-1400 m away, unreachable by the cut face). Reasoning:
  diorama section convention; rubric wants foundations visible on the cut faces.
- T13: cutaway camera placed at mid-recess height (y ~ -120..-150) looking straight into the pocket;
  any camera above y ~ -100 has the station roof slab occlude the room interior. Reasoning: verified by
  ray math + screenshots; the 40 m station opening only reads from near-head-on views.

## T13 (cutaway readability)
- Cutaway camera is a CLOSE-UP on the side face (project.md cameras list), not the whole 1600 m recess:
  ~1 km of coverage centred on the station (cam 200,-115,1850 -> lookAt -150,-155,860, fov 30). At full-recess
  framing the tunnels/pipes were sub-pixel; a closer view is what project.md asks for ("close on a side face").
- Underground exhibit content scaled up ~2x (baggage bore r 8.5->13, service r 5.5->9, pipes r 0.38->0.85,
  bags 2.4 m, lamps bigger) and interior point lights added/strengthened (5 lights, pools along each bore) plus
  platform-edge emissive lines: the recess is a museum cutaway exhibit, real-world bore diameters (3-5 m) can
  never read at diorama scale. Station room itself kept at real-ish scale (40 m opening reads fine).

- T14 (lights + post) split into T14a / T14b: too big for one session; lights verified first.
- Airport light points are exhibit-scaled (~2-3 m emissive spheres, real fittings ~0.3 m) so runway/
  taxiway light lines read at the zoomed-out hero distance; same museum-cutaway justification as the
  underground bores. Apron light pools faked with additive radial decals, not real spot lights (fps).
- Approach lighting truncated at the slab edge (x=-1970) per brief; one-way ops so green thresholds at
  the 09 ends and red end lights at the 27 ends only.
- T14b: chain order RenderPass -> DepthAO -> TiltShift -> UnrealBloom(0.62/0.5/1.05) -> SMAA -> Output ->
  Film(CA+vignette+grain, grain seeded by opsTime); custom passes = Pass subclasses w/ FullScreenQuad;
  each composer RT gets its OWN DepthTexture and a RenderPass wrapper feeds the freshly rendered one to
  AO/DOF (sampling the write buffer's own depth attachment is undefined in WebGL2 - reads 0). Chain is
  temporarily force-disabled (post.js `usePost`) until the composer depth bug is fixed - scene renders
  black with it on (verified: standalone RTs get depth, composer RTs do not).
- T14b depth fix: root cause was a WebGL feedback loop - with two composer buffers and two
  depth-consuming colour passes (AO then tilt), tilt writes into the very RT whose DepthTexture
  it samples; Chrome kills that draw with GL_INVALID_OPERATION (1282, probed via gl.getError)
  and the frame stays black. Fix: scene renders into a private depthRT (colour+DepthTexture),
  a CopyPass blits its colour into the composer read buffer, AO/tilt sample depthRT.depthTexture
  (attached to no chain-written buffer). One extra fullscreen quad; buffer parity now irrelevant.
- T14b tilt tuning: uMaxBlur h*0.013, uRange = clamp(focus*0.22, 320, 1600) so the miniature
  blur band reads at hero distance without smearing the focus strip.
- T15 cameras: hero holds a static shot (project.md: orbit camera is the one that circles); `orbit`
  auto-orbits ~240 s/lap when unpaused and autoOrbit on; O key toggles. Camera switches use a 1.6 s
  smootherstep blend of pos/target/fov; the `name` setter stays immediate (probes + URL params).
  `free` = OrbitControls (damped, 100-12000 m) with a whole-island default pose (az ~55 deg, el ~32,
  dist 5600); apply() never snaps a hand-placed free cam (controls.enabled gates it).
- T15 apron camera reframed from (-1180,38,-230)->(500,6,-235) (pier edge-on, blank wall) to
  (-330,18,-420)->(-80,6,-180): low oblique on pier B's west gate row with docked bridges + GSE,
  as project.md describes. apron-day still reads washed out (white hall wall fills right half) -
  look-pass item for T17/T18, not a camera fix.
- T15 check-scene liftoff detection: traffic.js never sets phase "rotate" (dead string; rotation
  happens inside "roll"), so liftoff = first "climb" sample preceded by non-climb and followed by a
  y increase (first climb sample has y == 0). Touchdown = flare/approach -> rollout with y <= 0.05.
- T16: controls panel in src/ui.js (owns nothing; writes params/systems); D + Space keys in ui.js,
  1-8/O stay in cameras.js; quality select reloads the page with new URL params (chain res + shadow
  map are build-time) like the lanka reference; post chain is always built so post=0 can toggle at
  runtime (post.setEnabled); ops speed scales the ops clock in real time only (paused seeks stay pure);
  cutaway-lights toggle hides underground fixtures + 7 point lights (underground.setLights);
  airport-lights toggle hides airportLights.group (obstruction lights go too - acceptable, lightsOn
  follows it).
- T16 extra: aircraft count was 23 vs acceptance >= 24 and only 1 freighter vs "at least two":
  added a second Kestrel freighter parked on the hangar apron maintenance strip (nose (-1150,-205),
  heading -90) - OBB x -1182..-1118 clears hgr walls (x1 -1200), service road (x -1080) and the GSE
  loop east leg (x -1110); overlaps stayed 0 in --all.

## T17 (look pass 1, partial)
- Three weakest items chosen: (1) strata richness on cut faces, (2) tilt-shift strength at hero,
  (3) ground materials (washed concrete + flat grass + day exposure). Reason: these are what the
  two rubric lines ("Miniature presentation", "Photoreal materials and light") are scored on and
  every screenshot showed them weak.
- Strata: root cause was twofold - 1024x512 canvas stretched over 4000 m faces (7x horizontal
  stretch) AND repeat.x=0.0005 bug on +/-x faces (one texel column). Chose 2048x1024 canvas +
  MirroredRepeatWrapping + repeat.x = faceW/556 (STRATA_HSPAN) for uniform texel density instead of
  more resolution alone; added grayscale bump canvas (bumpScale 2.0) for raking-light relief.
  Detail frequencies chosen ~1.5-6 m cells after a first attempt at 0.5-1 m cells vanished at
  cutaway distance (screen ~1-2.5 px/m).
- Day exposure 0.78 -> 0.72 and concrete albedo 0.43 -> 0.37 together (each alone insufficient;
  apron-day meanLum 0.434 was the wash-out evidence).
- Cutaway CAMERA reframe (frame is mostly empty strata bands) deferred to T18: it is a composition
  fix, not a materials/light fix, and T17 owns the materials line.

## T17 session 2 (day wash-out root causes + cleanup)
- Day "milky veil" was NOT albedo: post vs post-off pixel-equal after fixing bloom threshold
  (1.05 -> 1.5). Sunlit white paint/concrete sit at ~1.0-1.2 linear and bloomed; light points are
  2.7-4.0 linear so night bloom survives. Chose threshold over exposure surgery (exposure would
  darken the whole day state; hero-day was already fine).
- Day sun 4.4 -> 3.9 and concrete albedo 0.37 -> 0.33 with wider pour-tone spread: apron-day
  meanLum 0.434 -> 0.355 (target band 0.30-0.35), brightPct 0 in all views.
- Terminal hall wall smears: plain BoxGeometry maps 0..1 UVs per face, so the 256 px cladding canvas
  stretched over the 1480 m wall. wallBox() tiles at 12 m/repeat; darker base + rougher material.
- Aircraft beacons: dim by material color (shared matLight + registerLightMat for traffic clone
  materials) instead of visibility - by day they should read as small dots, not bloom stars.
- Tilt uRange min 320 -> 420: at the 347 m apron focus the old floor blurred the whole foreground.
- views.json review views gained ui=0 (T01 spec had been missed since T01; panel overlaid every
  review screenshot). Data-file fix, not a tools/ code change.
- T18: station room (540x24 m) and train (56x8.6 m cars) rescaled together to exhibit scale; the old
  780x40 m room with a real-scale train read as an empty warehouse. Recess back wall tinted 0x6f6862
  for cavity contrast; cutaway cam re-aimed to (560,-150,1420)->(-80,-230,910) fov 38 (11 probe poses
  compared). Hero zoom change deferred pending an 8-orbitpos islandOnScreen probe (6400 was chosen
  because 5900 clipped corners between samples).
- T18 (session 3): hero dist 6000 (probe-hero.js: 8/8 corners at hero + 8 orbit az; 5800 clips); apron cam
  raised/closer (probe-apron pose 7) + terminal.js airside glazing band on the blank hall wall; tower cam
  (1150,560,760)->(-250,0,-170) fov 46 (probe-tower pose 7); smoke 10 puffs/5 s/scale 6+30a; viaduct
  girders+parapets+pier caps; jumbo pylons darkened but ACCEPTED as still hidden (nacelle/wing overlap
  makes side-visible pylon impossible without breaking engine ground clearance); hotel end-face stretch
  proven not-a-bug via probe-hotel.js and closed.
- T18 (final): day apron pallor root cause was post, not albedo alone - tilt-shift DOF blurred the low
  apron cam's foreground sheet and bloom threshold 1.5 caught sunlit paint (~1.1-1.7 linear day) into a
  milky veil. Fixed by camera-height-scaled tilt uMaxBlur (0.35 + y/600, clamped 0.35..1) and
  post.setDayFactor(1-nightF) raising bloom threshold to 2.4 by day; plus concrete albedo 0.33->0.28,
  wider pour spread/stains/grooves. Did NOT lower sun/exposure again. Verified edgePct up in every view
  (apron-day 7.5->9.1, tower 7.4->10.6, cutaway 8.6->11), runway bokeh and hero tilt unchanged.

## T19 (final review session)
- assets/CREDITS.md created stating zero downloaded assets (all procedural; three.js r187 vendored
  via npm pack, MIT) - the acceptance check requires the file to exist and list everything.
- docs/shots/ carries exactly the 12 views.json review screenshots (no probe shots) so the human
  preview is unambiguous.
- Rubric re-confirmed >= 4 by looking at hero-sunset/day, top, apron-sunset, runway-landing, cutaway,
  tower, ui-panel this session (orbit/free reviewed in T18). No further look-pass work; a later
  session could add a polish task instead of reopening tuned systems.
