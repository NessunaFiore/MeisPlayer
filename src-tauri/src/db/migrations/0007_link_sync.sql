-- Cómo quedó cada lista la última vez que se igualó con un teléfono.
CREATE TABLE link_lists(
  device TEXT NOT NULL,
  pc_list INTEGER NOT NULL,
  phone_list INTEGER NOT NULL,
  name TEXT NOT NULL,
  pc_digest TEXT NOT NULL DEFAULT '',
  phone_digest TEXT NOT NULL DEFAULT '',
  PRIMARY KEY(device, pc_list)
);
-- Sin una de las dos partes: ese dispositivo no encontró la canción.
CREATE TABLE link_items(
  device TEXT NOT NULL,
  pc_list INTEGER NOT NULL,
  pos INTEGER NOT NULL,
  pc_track TEXT,
  phone_track TEXT,
  PRIMARY KEY(device, pc_list, pos)
);
