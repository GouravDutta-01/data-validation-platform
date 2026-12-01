import { Link as RouterLink, Route, Routes } from "react-router-dom";
import { AppBar, Box, Button, Container, Toolbar, Typography } from "@mui/material";
import TransformationTest from "./pages/TransformationTest";
import ReconciliationTest from "./pages/ReconciliationTest";
import HistoryPage from "./pages/HistoryPage";

function HomePage() {
  return <Typography variant="h4">DQ Platform</Typography>;
}

export default function App() {
  return (
    <Box>
      <AppBar position="static">
        <Toolbar>
          <Typography variant="h6" sx={{ flexGrow: 1 }}>
            DQ Platform
          </Typography>
          <Button color="inherit" component={RouterLink} to="/">
            Home
          </Button>
          <Button color="inherit" component={RouterLink} to="/transformation">
            Transformation Test
          </Button>
          <Button color="inherit" component={RouterLink} to="/reconciliation">
            Reconciliation
          </Button>
          <Button color="inherit" component={RouterLink} to="/history">
            History
          </Button>
        </Toolbar>
      </AppBar>
      <Container maxWidth="xl" sx={{ py: 3 }}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/transformation" element={<TransformationTest />} />
          <Route path="/reconciliation" element={<ReconciliationTest />} />
          <Route path="/history" element={<HistoryPage />} />
        </Routes>
      </Container>
    </Box>
  );
}
