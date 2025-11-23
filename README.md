Manya Rajib Jain (210004027)
Dr Akshay Pratap Singh
Civil Engineering, IIT Indore

Two-way slab design package

Run the Streamlit app:

```bash
pip install -r requirements.txt
streamlit run two_way_app.py
```

Or run the CLI two-way designer directly:

```bash
python two_way_slab_designer.py --Lx 4 --Ly 10 --live 4 --finish 1 --fck 25 --fy 415
```

Notes: Replace table approximations in `two_way_slab_designer.py` with exact IS-456 tables for production accuracy.
