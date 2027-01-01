import { Heart } from 'lucide-react';
import { IconButton } from '../../components/ui/IconButton/IconButton';
import { useT } from '../../i18n';
import { favoriteLabel, useFavorites } from '../../services/queries/favorites';
import { isOnlyThere } from '../../stores/phonePlayer';
import { usePlayer } from '../../stores/player';

/** Marca o quita de favoritos la canción que suena. */
export function FavoriteButton() {
  const t = useT();
  const { favorites, onFavorite } = useFavorites();
  const track = usePlayer((s) => s.player.item?.track);
  const favorite = track !== undefined && favorites.includes(track.id);
  return (
    <IconButton
      icon={Heart}
      label={t(favoriteLabel(favorite))}
      active={favorite}
      filled={favorite}
      disabled={!track || isOnlyThere(track)}
      onClick={() => track && onFavorite(track)}
    />
  );
}
