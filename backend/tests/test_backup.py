from app import backup


def test_borra_solo_las_copias_antiguas_de_aleph(tmp_path):
    for d in range(1, 19):
        (tmp_path / f"aleph-2026-12-{d:02d}.dump").write_text("x")
    (tmp_path / "otra-cosa.dump").write_text("x")
    old = backup.prune(tmp_path, keep=14)
    assert [f.name for f in old] == [f"aleph-2026-12-0{d}.dump" for d in range(1, 5)]
    assert len(list(tmp_path.glob("aleph-*.dump"))) == 14 and (tmp_path / "otra-cosa.dump").exists()


def test_segunda_copia(monkeypatch, tmp_path):
    monkeypatch.setenv("BACKUP_COPY_DIR", "no")
    assert backup.copy_dir() is None
    monkeypatch.setenv("BACKUP_COPY_DIR", str(tmp_path))
    assert backup.copy_dir() == tmp_path
    monkeypatch.delenv("BACKUP_COPY_DIR")
    monkeypatch.setenv("OneDrive", str(tmp_path))
    assert backup.copy_dir() == tmp_path / "Aleph" / "copias"
