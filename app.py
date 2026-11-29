import streamlit as st
st.title("Alphapy EURO STOXX 50 FF3 Enhanced")
tilt = st.slider("Tilt per score (pp)", 0.0, 1.5, 0.5, 0.25)
st.write("Selected tilt:", tilt)
