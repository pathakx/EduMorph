import { createContext, useContext, useState } from 'react';

const AppContext = createContext(null);

export function AppProvider({ children }) {
    const [isTeacherMode, setIsTeacherMode] = useState(false);
    const [teacherAlerts, setTeacherAlerts] = useState([]);
    const [activeAlert, setActiveAlert] = useState(null); // alert driving remedial panel

    return (
        <AppContext.Provider value={{
            isTeacherMode, setIsTeacherMode,
            teacherAlerts, setTeacherAlerts,
            activeAlert, setActiveAlert,
        }}>
            {children}
        </AppContext.Provider>
    );
}

export function useAppContext() {
    const ctx = useContext(AppContext);
    if (!ctx) throw new Error('useAppContext must be used inside AppProvider');
    return ctx;
}
