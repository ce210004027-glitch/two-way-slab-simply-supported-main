"""
Two-way slab design module
Author headers (added as requested):
Manya Rajib Jain (210004027)
Dr Akshay Pratap Singh
Civil Engineering, IIT Indore

This module implements a compact two-way slab design engine. Replace table approximations with verified IS table JSON for production.
"""


# two_way_slab_designer.py
# Compact two-way slab design module (scriptable, non-GUI)
# Produces a design result object and simple text report.
# Author: generated for user
# Intended to be similar in structure to the uploaded one_way_slab_designer.py

from dataclasses import dataclass
import math
from typing import Optional, Dict

# --- Constants / compact IS approximations ---
UNIT_WEIGHT_BY_FCK = {20:25.0,25:25.0,30:25.0,35:25.0}
XU_MAX_BY_FY = {250:0.53,415:0.48,500:0.46}

# Compact Table 27 (ly/lx vs alpha_x, alpha_y) - conservative approximate values
TABLE27 = [
    (1.0, 0.062, 0.062),
    (1.25, 0.085, 0.055),
    (1.5, 0.105, 0.048),
    (1.75, 0.118, 0.044),
    (2.0, 0.130, 0.040),
]

# Simple SP-16 like table for Pt (%) vs M/(b d^2) for fy =415 (approx)
SP16 = [
    (0.05, 0.08),
    (0.10, 0.20),
    (0.15, 0.32),
    (0.20, 0.44),
    (0.25, 0.58),
    (0.30, 0.75),
]

BAR_AREAS = {8:50.27,10:78.54,12:113.10,16:201.06,20:314.16}

def linear_interp(x, x0, y0, x1, y1):
    if x1 == x0: return y0
    return y0 + (y1-y0)*(x-x0)/(x1-x0)

def lookup_table27(ratio):
    arr = TABLE27
    if ratio <= arr[0][0]: return arr[0][1], arr[0][2]
    if ratio >= arr[-1][0]: return arr[-1][1], arr[-1][2]
    for i in range(len(arr)-1):
        r0, ax0, ay0 = arr[i]
        r1, ax1, ay1 = arr[i+1]
        if r0 <= ratio <= r1:
            ax = linear_interp(ratio, r0, ax0, r1, ax1)
            ay = linear_interp(ratio, r0, ay0, r1, ay1)
            return ax, ay
    return arr[-1][1], arr[-1][2]

def lookup_Pt(Mbd2):
    rows = SP16
    if Mbd2 <= rows[0][0]: return rows[0][1]
    if Mbd2 >= rows[-1][0]: return rows[-1][1]
    for i in range(len(rows)-1):
        x0,y0 = rows[i]; x1,y1 = rows[i+1]
        if x0 <= Mbd2 <= x1:
            return linear_interp(Mbd2, x0, y0, x1, y1)
    return rows[-1][1]

def unit_weight_for_fck(fck):
    keys = sorted(UNIT_WEIGHT_BY_FCK.keys())
    return UNIT_WEIGHT_BY_FCK[min(keys, key=lambda k:abs(k-fck))]

def mu_limit_coefficient_for_fy(fy):
    nearest = min(sorted(XU_MAX_BY_FY.keys()), key=lambda k:abs(k-fy))
    xu = XU_MAX_BY_FY[nearest]
    return 0.36*xu*(1.0-0.42*xu)

@dataclass
class TwoWayResult:
    Lx: float; Ly: float; D_input_mm: Optional[float]; D_used_mm: float; d_mm: float
    fck: float; fy: float; unit_wt: float
    dead_self: float; dead_total: float; live: float; w_factored: float
    lx_eff: float; ly_eff: float; ratio: float; alpha_x: float; alpha_y: float
    Mx: float; My: float; governing_Mu: float
    d_req_mm: Optional[float]; Pt_x: float; Pt_y: float; Ast_x: float; Ast_y: float
    bar_x: Dict; bar_y: Dict; dist: Dict; shear: Dict; deflection: Dict; notes: Dict[str,str]

def design_two_way(Lx, Ly, D_input_mm=None, finish_kNpm2=1.0, live_kNpm2=4.0, fck=25.0, fy=415.0, support_width_x_mm=230, support_width_y_mm=230, pref_bar_dia_mm=None, max_agg_mm=20, gamma=1.5, tolerance=0.15):
    notes = {}
    # ensure Lx <= Ly
    swapped = False
    if Lx > Ly:
        Lx, Ly = Ly, Lx
        swapped = True
        notes['spans_swapped'] = 'Lx and Ly swapped so Lx <= Ly'
    # two-way check
    if Ly / Lx >= 2.0:
        raise ValueError('ly/lx >= 2.0: panel behaves one-way; use one-way tool or change geometry.')

    unit_wt = unit_weight_for_fck(fck)
    # cover rule (nominal 20 mm, reduce by 5 for bars <=12 mm)
    nominal_cover = 20.0
    main_bar_dia = pref_bar_dia_mm if pref_bar_dia_mm is not None else 12.0
    clear_cover = nominal_cover - 5.0 if main_bar_dia <= 12.0 else nominal_cover

    # determine depth
    top_bar_dia = 8.0
    if D_input_mm is not None:
        D_used = D_input_mm
        d_mm = D_used - clear_cover - top_bar_dia/2.0
    else:
        # heuristic starting d = Lx/25
        d_mm = (Lx / 25.0)*1000.0
        D_used = d_mm + clear_cover + top_bar_dia/2.0

    # effective spans (IS): min(clear span + d OR center to center)
    # assume clear span = input Lx, Ly; center-to-center approx = span + support_width/1000
    ctoc_x = Lx + support_width_x_mm/1000.0 if support_width_x_mm else Lx + d_mm/1000.0
    ctoc_y = Ly + support_width_y_mm/1000.0 if support_width_y_mm else Ly + d_mm/1000.0
    lx_eff = min(Lx + d_mm/1000.0, ctoc_x)
    ly_eff = min(Ly + d_mm/1000.0, ctoc_y)

    # loads
    dead_self = unit_wt*(D_used/1000.0)
    dead_total = dead_self + finish_kNpm2
    total_service = dead_total + live_kNpm2
    w_factored = gamma * total_service  # kN/m2 (per m width use directly)

    # moments using Table 27 (use lx as short span for lx**2)
    ratio = ly_eff / lx_eff
    alpha_x, alpha_y = lookup_table27(ratio)
    Mx = alpha_x * w_factored * lx_eff**2
    My = alpha_y * w_factored * lx_eff**2

    governing_Mu = max(Mx, My)

    # required depth from Mu_lim
    coef = mu_limit_coefficient_for_fy(fy)
    # Mu (kN.m per m) -> N.mm
    Mu_Nmm = governing_Mu * 1e6
    denom = coef * 1000.0 * fck  # b=1000 mm folded into formula
    d_req_mm = math.sqrt(Mu_Nmm / denom) if denom>0 else None

    if d_req_mm is not None and d_mm < d_req_mm:
        notes['depth_increased'] = f'd increased from {d_mm:.1f} mm to {d_req_mm:.1f} mm to satisfy strength'
        d_mm = d_req_mm
        D_used = d_mm + clear_cover + top_bar_dia/2.0
        # recompute effective spans and moments
        lx_eff = min(Lx + d_mm/1000.0, ctoc_x)
        ly_eff = min(Ly + d_mm/1000.0, ctoc_y)
        ratio = ly_eff / lx_eff
        alpha_x, alpha_y = lookup_table27(ratio)
        Mx = alpha_x * w_factored * lx_eff**2
        My = alpha_y * w_factored * lx_eff**2

    # compute required steel using SP16-like lookup for each direction
    # M/(b d^2)
    Mbd2_x = Mx * 1e6 / (1000.0 * d_mm**2)
    Mbd2_y = My * 1e6 / (1000.0 * d_mm**2)
    Pt_x = lookup_Pt(Mbd2_x)
    Pt_y = lookup_Pt(Mbd2_y)
    Ast_x = Pt_x/100.0 * 1000.0 * d_mm
    Ast_y = Pt_y/100.0 * 1000.0 * d_mm

    # enforce min steel 0.12% of bd (using overall D_used)
    Ast_min = 0.0012 * 1000.0 * D_used
    if Ast_x < Ast_min:
        Ast_x = Ast_min; notes['Ast_x_min'] = 'Ast_x raised to minimum'
    if Ast_y < Ast_min:
        Ast_y = Ast_min; notes['Ast_y_min'] = 'Ast_y raised to minimum'

    # choose practical bars & spacing (15% rule)
    def pick_bar(As_req, d_mm, candidates=[16,12,10,8]):
        for dia in candidates:
            A_bar = BAR_AREAS.get(dia)
            if A_bar is None: continue
            n_required = As_req / A_bar
            S_calc = 1000.0 / n_required if n_required>0 else 300.0
            spacing_limit = min(3.0*d_mm, 300.0)
            S_calc = min(S_calc, spacing_limit)
            lower = (1.0 - tolerance) * S_calc
            # multiples of 25 first
            multiples25 = [s for s in range(25, int(spacing_limit)+25, 25) if lower <= s <= S_calc]
            if multiples25:
                s = max(multiples25)
                n = math.floor(1000.0/s)
                As_prov = n * A_bar
                if As_prov >= As_req:
                    return {'dia':dia,'spacing':s,'As_prov':As_prov,'n_per_m':n}
            # fallback to multiples of 5
            multiples5 = [s for s in range(5, int(spacing_limit)+5, 5) if lower <= s <= S_calc]
            if multiples5:
                s = max(multiples5)
                n = math.floor(1000.0/s)
                As_prov = n * A_bar
                if As_prov >= As_req:
                    return {'dia':dia,'spacing':s,'As_prov':As_prov,'n_per_m':n}
        # if not returned, pick closest conservative option with smallest spacing of first candidate
        dia = candidates[-1]
        A_bar = BAR_AREAS[dia]
        s = min(25, int(min(3.0*d_mm,300.0)))
        n = math.floor(1000.0/s)
        return {'dia':dia,'spacing':s,'As_prov': n*A_bar,'n_per_m':n}

    bar_x = pick_bar(Ast_x, d_mm, candidates=[16,12,10,8])
    bar_y = pick_bar(Ast_y, d_mm, candidates=[12,10,8])

    # distribution bars (default 8 mm)
    dist_dia = 8
    A_dist = BAR_AREAS[dist_dia]
    Ast_dist_req = 0.0012 * 1000.0 * D_used
    n_req = Ast_dist_req / A_dist if A_dist>0 else 0
    S_calc_dist = 1000.0 / n_req if n_req>0 else 200.0
    spacing_dist = min(200, max(75, int(round(S_calc_dist/25.0))*25))

    dist = {'dia':dist_dia, 'spacing':spacing_dist, 'As_prov': (math.floor(1000.0/spacing_dist)*A_dist)}

    # shear check (shorter span strip)
    # Vu = w * lx_eff / 2 per m width
    Vu = w_factored * lx_eff / 2.0
    tau_v = (Vu*1000.0) / (1000.0 * d_mm)
    # simplified tau_c from SP-16 like mapping using Pt_x
    # conservative constant
    tau_c = 0.4  # N/mm2 approximate; replace with table lookup for accuracy
    shear_ok = tau_v <= tau_c

    shear = {'Vu_kN': Vu, 'tau_v': tau_v, 'tau_c': tau_c, 'shear_ok': shear_ok}

    # deflection check (simplified)
    As_prov_x = bar_x['As_prov']
    fs = 0.58 * fy * (Ast_x / As_prov_x) if As_prov_x>0 else 0.0
    fs_ratio = fs / fy if fy>0 else 0.0
    # approximate K
    K = 1.0 + 2.0 * ( (Pt_x) / 1.0 ) * (1.0 - 0.4*fs_ratio)
    Ld_actual = (lx_eff*1000.0) / d_mm
    Ld_allowed = 20.0 * K
    deflection = {'fs': fs, 'K': K, 'L_d_actual': Ld_actual, 'L_d_allowed': Ld_allowed, 'ok': Ld_actual <= Ld_allowed}

    result = TwoWayResult(Lx=Lx, Ly=Ly, D_input_mm=D_input_mm, D_used_mm=D_used, d_mm=d_mm, fck=fck, fy=fy, unit_wt=unit_wt,
                          dead_self=dead_self, dead_total=dead_total, live=live_kNpm2, w_factored=w_factored,
                          lx_eff=lx_eff, ly_eff=ly_eff, ratio=ratio, alpha_x=alpha_x, alpha_y=alpha_y,
                          Mx=Mx, My=My, governing_Mu=governing_Mu, d_req_mm=d_req_mm, Pt_x=Pt_x, Pt_y=Pt_y,
                          Ast_x=Ast_x, Ast_y=Ast_y, bar_x=bar_x, bar_y=bar_y, dist=dist, shear=shear, deflection=deflection, notes=notes)
    return result

def print_report(res):
    lines = []
    lines.append('Two-way slab design summary')
    lines.append(f'Lx = {res.Lx} m, Ly = {res.Ly} m')
    lines.append(f'D used = {res.D_used_mm:.1f} mm, d = {res.d_mm:.1f} mm (clear cover applied)')
    lines.append(f'Unit wt = {res.unit_wt} kN/m3')
    lines.append(f'Factored w = {res.w_factored:.3f} kN/m2')
    lines.append(f'Mx = {res.Mx:.3f} kN.m/m, My = {res.My:.3f} kN.m/m')
    lines.append(f'Governing Mu = {res.governing_Mu:.3f} kN.m/m')
    lines.append(f'Ast_x_req = {res.Ast_x:.1f} mm2/m, Provided = {res.bar_x["dia"]} mm @ {res.bar_x["spacing"]} mm (Ast_prov = {res.bar_x["As_prov"]:.1f})')
    lines.append(f'Ast_y_req = {res.Ast_y:.1f} mm2/m, Provided = {res.bar_y["dia"]} mm @ {res.bar_y["spacing"]} mm (Ast_prov = {res.bar_y["As_prov"]:.1f})')
    lines.append(f'Distribution: {res.dist["dia"]} mm @ {res.dist["spacing"]} mm c/c')
    lines.append(f'Shear: Vu = {res.shear["Vu_kN"]:.2f} kN, tau_v = {res.shear["tau_v"]:.3f} N/mm2, tau_c = {res.shear["tau_c"]:.3f} N/mm2, ok={res.shear["shear_ok"]}')
    lines.append(f'Deflection L/d = {res.deflection["L_d_actual"]:.2f}, allowed = {res.deflection["L_d_allowed"]:.2f}, ok={res.deflection["ok"]}')
    if res.notes:
        lines.append('Notes:')
        for k,v in res.notes.items():
            lines.append(f' - {k}: {v}')
    return '\\n'.join(lines)

# If run as script, run the example from the image (Lx=4, Ly=10, live=4, finish=1, fck=25, fy=415)
if __name__ == '__main__':
    example = design_two_way(Lx=4.0, Ly=10.0, D_input_mm=None, finish_kNpm2=1.0, live_kNpm2=4.0, fck=25.0, fy=415.0, support_width_x_mm=230, support_width_y_mm=230)
    print(print_report(example))


# ----------------- Command-line interface -----------------
if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Two-way slab design runner (text output)')
    parser.add_argument('--Lx', type=float, default=4.0, help='Shorter clear span (m)')
    parser.add_argument('--Ly', type=float, default=10.0, help='Longer clear span (m)')
    parser.add_argument('--D', type=float, default=0.0, help='Overall slab depth D (mm), 0 to auto')
    parser.add_argument('--finish', type=float, default=1.0, help='Floor finish dead load (kN/m2)')
    parser.add_argument('--live', type=float, default=4.0, help='Live load (kN/m2)')
    parser.add_argument('--fck', type=float, default=25.0, help='Concrete grade fck (MPa)')
    parser.add_argument('--fy', type=float, default=415.0, help='Steel grade fy (N/mm2)')
    parser.add_argument('--supportx', type=float, default=230.0, help='Support width along Lx (mm)')
    parser.add_argument('--supporty', type=float, default=230.0, help='Support width along Ly (mm)')
    parser.add_argument('--prefbar', type=float, default=12.0, help='Preferred main bar dia (mm)')
    args = parser.parse_args()
    D_input = args.D if args.D>0 else None
    res = design_two_way(Lx=args.Lx, Ly=args.Ly, D_input_mm=D_input, finish_kNpm2=args.finish, live_kNpm2=args.live, fck=args.fck, fy=args.fy, support_width_x_mm=args.supportx, support_width_y_mm=args.supporty, pref_bar_dia_mm=args.prefbar)
    print(print_report(res))
