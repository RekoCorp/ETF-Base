from etfbase.isin import is_valid_isin


def test_valid():
    for i in ["IE00B4ND3602", "FR001400U5Q4", "LU1681046931", "US46140H1068", "IE00B1FZSF77"]:
        assert is_valid_isin(i), i


def test_invalid():
    assert not is_valid_isin("IE00B1FZSN43")   # erreur trouvée dans la liste de départ
    assert not is_valid_isin("IE00B4ND360")    # trop court
    assert not is_valid_isin("ie00b4nd3602")   # minuscules
    assert not is_valid_isin("")
