import {
  AppBar,
  Box,
  Drawer,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Toolbar,
  Typography,
} from "@mui/material";
import HomeIcon from "@mui/icons-material/Home";
import TransformIcon from "@mui/icons-material/Transform";
import CompareArrowsIcon from "@mui/icons-material/CompareArrows";
import { Link as RouterLink, Outlet, useLocation } from "react-router-dom";

const DRAWER_WIDTH = 240;

const NAV_ITEMS = [
  { label: "Home", path: "/", icon: <HomeIcon /> },
  { label: "Transformation Validation", path: "/transformation", icon: <TransformIcon /> },
  { label: "Reconciliation", path: "/reconciliation", icon: <CompareArrowsIcon /> },
];

export default function AppLayout() {
  const location = useLocation();

  return (
    <Box sx={{ display: "flex" }}>
      <AppBar position="fixed" sx={{ zIndex: (theme) => theme.zIndex.drawer + 1 }}>
        <Toolbar>
          <Typography variant="h6" noWrap>
            Data Quality &amp; Reconciliation Platform
          </Typography>
        </Toolbar>
      </AppBar>

      <Drawer
        variant="permanent"
        sx={{
          width: DRAWER_WIDTH,
          flexShrink: 0,
          "& .MuiDrawer-paper": { width: DRAWER_WIDTH, boxSizing: "border-box" },
        }}
      >
        <Toolbar />
        <List>
          {NAV_ITEMS.map((item) => (
            <ListItemButton
              key={item.path}
              component={RouterLink}
              to={item.path}
              selected={location.pathname === item.path}
            >
              <ListItemIcon>{item.icon}</ListItemIcon>
              <ListItemText primary={item.label} />
            </ListItemButton>
          ))}
        </List>
      </Drawer>

      <Box component="main" sx={{ flexGrow: 1, p: 3 }}>
        <Toolbar />
        <Outlet />
      </Box>
    </Box>
  );
}
