# Streamlit wrapper for two_way_slab_designer
# Author headers:
# Manya Rajib Jain (210004027)
# Dr Akshay Pratap Singh
# Civil Engineering, IIT Indore


import streamlit as st
from two_way_slab_designer import design_two_way, print_report
import pandas as pd
from datetime import datetime

st.set_page_config(page_title="Two-way Slab Designer", layout="wide")

st.title("Two-way Slab Designer (Extractable package)")
st.markdown('''**Manya Rajib Jain (210004027)**  
**Dr Akshay Pratap Singh**  
**Civil Engineering, IIT Indore**''')
st.write("Enter slab parameters (the example from your image is preloaded). Tables use conservative IS approximations; full IS tables can be embedded by replacing the JSON in two_way_slab_designer.py.")

with st.sidebar:
    st.header("Geometry & Loads")
    Lx = st.number_input("Lx (shorter clear span) [m]", min_value=0.5, value=4.0, step=0.1)
    Ly = st.number_input("Ly (longer clear span) [m]", min_value=0.5, value=10.0, step=0.1)
    D_input = st.number_input("Slab overall thickness D_input [mm] (leave 0 to auto)", min_value=0.0, value=0.0, step=10.0)
    if D_input == 0.0:
        D_input = None
    finish = st.number_input("Floor finish / superimposed dead load [kN/m²]", value=1.0, step=0.1)
    live = st.number_input("Live load [kN/m²]", value=4.0, step=0.1)
    fck = st.selectbox("Concrete grade fck [MPa]", options=[20,25,30,35,40], index=1)
    fy = st.selectbox("Steel grade fy [N/mm²]", options=[250,415,500], index=1)
    support_width_x = st.number_input("Wall/support width along Lx [mm]", value=230)
    support_width_y = st.number_input("Wall/support width along Ly [mm]", value=230)
    pref_bar = st.selectbox("Preferred primary bar diameter [mm] (optional)", options=[None,8,10,12,16,20], index=0)
    if pref_bar is None:
        pref_bar = None
    gamma = st.number_input("Design combination factor (gamma)", value=1.5)
    tolerance = st.number_input("Rounding tolerance (fraction)", value=0.15)
    run = st.button("Run design")

if run:
    try:
        res = design_two_way(Lx=Lx, Ly=Ly, D_input_mm=D_input, finish_kNpm2=finish, live_kNpm2=live, fck=fck, fy=fy, support_width_x_mm=support_width_x, support_width_y_mm=support_width_y, pref_bar_dia_mm=pref_bar, gamma=gamma, tolerance=tolerance)
    except Exception as e:
        st.error("Design error: " + str(e))
        raise e
    st.subheader("Summary")
    st.markdown(f"- **Spans used:** Lx={res.Lx:.3f} m, Ly={res.Ly:.3f} m\n- **Overall depth used:** D={res.D_used_mm:.1f} mm, effective depth d={res.d_mm:.1f} mm\n- **Factored load w:** {res.w_factored:.3f} kN/m²")
    st.subheader("Moments and reinforcement")
    df = pd.DataFrame([{"Direction":"x (short)","Mx (kN·m/m)":res.Mx,"Pt (%)":res.Pt_x,"Ast_req (mm2/m)":res.Ast_x,"Provided dia (mm)":res.bar_x["dia"],"Spacing (mm)":res.bar_x["spacing"],"Ast_prov (mm2/m)":res.bar_x["As_prov"]},
                       {"Direction":"y (long)","Mx (kN·m/m)":res.My,"Pt (%)":res.Pt_y,"Ast_req (mm2/m)":res.Ast_y,"Provided dia (mm)":res.bar_y["dia"],"Spacing (mm)":res.bar_y["spacing"],"Ast_prov (mm2/m)":res.bar_y["As_prov"]}])
    st.dataframe(df)
    st.subheader("Distribution bars")
    st.write(f'{res.dist["dia"]} mm @ {res.dist["spacing"]} mm c/c (Ast_prov = {res.dist["As_prov"]:.1f} mm²/m)')
    st.subheader("Shear & Deflection")
    st.write(f'Vu = {res.shear["Vu_kN"]:.2f} kN, tau_v = {res.shear["tau_v"]:.3f} N/mm², tau_c = {res.shear["tau_c"]:.3f} N/mm², shear OK = {res.shear["shear_ok"]}')
    st.write(f'L/d actual = {res.deflection["L_d_actual"]:.2f}, allowed = {res.deflection["L_d_allowed"]:.2f}, deflection OK = {res.deflection["ok"]}')
    if res.notes:
        st.subheader("Notes & warnings")
        for k,v in res.notes.items():
            st.warning(f'{k}: {v}')

    # Downloadable report (text)
    report_text = print_report(res)
    st.download_button(label="Download design report (txt)", data=report_text, file_name=f"two_way_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
    st.success("Design complete. You can modify two_way_slab_designer.py to embed full IS tables (JSON) for higher fidelity.")

else:
    st.info("Change inputs in the sidebar and click 'Run design' to compute.")

